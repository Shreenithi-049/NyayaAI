"""Keep Windows translation inference out of the API process."""

import atexit
import multiprocessing
from threading import Lock
from time import monotonic

from loguru import logger

from app.services.translation_service import (
    TranslationTimedOut, TranslationUnavailable, check_deadline, translation_service,
)


def _serve(connection):
    with connection:
        import torch

        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        while True:
            try:
                texts, target, source, deadline, search_query = connection.recv()
            except EOFError:
                return
            try:
                result = translation_service.translate_batch(texts, target, source, deadline=deadline, search_query=search_query)
                connection.send(("ok", result))
            except TranslationTimedOut:
                connection.send(("timeout", None))
            except TranslationUnavailable:
                connection.send(("unavailable", None))


class WindowsTranslationWorker:
    """Used by the existing single translation queue thread."""

    def __init__(self):
        self._process = None
        self._connection = None
        self._lock = Lock()

    def close(self):
        if self._connection is not None:
            self._connection.close()
            self._connection = None
        if self._process is not None:
            process, self._process = self._process, None
            if process.is_alive():
                process.terminate()
            process.join()
            process.close()

    def _start(self):
        context = multiprocessing.get_context("spawn")
        parent, child = context.Pipe()
        process = context.Process(target=_serve, args=(child,), daemon=True, name="indictrans2")
        try:
            process.start()
        except BaseException:
            parent.close()
            raise
        finally:
            child.close()
        self._connection = parent
        self._process = process

    def translate_batch(self, texts, target, source, *, deadline, search_query=False):
        # Direct query translations and queued document translations share one pipe.
        if not self._lock.acquire(timeout=max(0, deadline - monotonic())):
            raise TranslationTimedOut("Translation queue deadline exceeded.")
        try:
            return self._request(texts, target, source, deadline, search_query)
        finally:
            self._lock.release()

    def _request(self, texts, target, source, deadline, search_query):
        check_deadline(deadline)
        try:
            if self._process is None or not self._process.is_alive():
                self.close()
                self._start()
            self._connection.send((texts, target, source, deadline, search_query))
            if not self._connection.poll(max(0, deadline - monotonic())):
                raise TranslationTimedOut("Translation exceeded its time budget.")
            status, result = self._connection.recv()
        except TranslationTimedOut:
            self.close()
            raise
        except (EOFError, OSError, RuntimeError) as error:
            logger.warning("Windows translation worker failed ({})", type(error).__name__)
            self.close()
            raise TranslationUnavailable("Local translation worker is unavailable.") from None
        if status == "timeout":
            raise TranslationTimedOut("Translation exceeded its time budget.")
        if status != "ok":
            raise TranslationUnavailable("Local translation could not run.")
        return result


windows_translation_worker = WindowsTranslationWorker()
atexit.register(windows_translation_worker.close)
