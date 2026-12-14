from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from datetime import datetime, timezone
from functools import lru_cache, partial
from importlib.metadata import PackageNotFoundError, version
import sys
from threading import Lock
from time import monotonic, perf_counter

from loguru import logger
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.translation_cache import TranslationCache
from app.services.legal_translation import digest, legal_parts, load_glossary, serialized
from app.services.translation_service import (
    TranslationBusy, TranslationTimedOut, TranslationUnavailable, check_deadline,
    checkpoint_identity, direction_for, resolve_sources, translation_service as local_translation_service,
)

from app.services.windows_translation_worker import windows_translation_worker

translation_service = windows_translation_worker if sys.platform == "win32" else local_translation_service

_CACHE_FORMAT = "legal-spans-v6"
_WORKER = ThreadPoolExecutor(max_workers=1, thread_name_prefix="translation")
_INFLIGHT = {}
_INFLIGHT_LOCK = Lock()


@lru_cache(maxsize=1)
def _runtime_versions():
    try:
        return tuple(version(package) for package in ("indictranstoolkit", "transformers", "sentencepiece"))
    except PackageNotFoundError:
        return ("translation-runtime-unavailable",)


def _read(bind, user_id, keys):
    with Session(bind) as session:
        return dict(session.execute(
            select(TranslationCache.key, TranslationCache.translated_text)
            .where(TranslationCache.user_id == user_id, TranslationCache.key.in_(keys))
        ).all())


def _write(bind, rows):
    insert = sqlite_insert if bind.dialect.name == "sqlite" else postgres_insert
    with Session(bind) as session:
        session.execute(insert(TranslationCache).values(rows).on_conflict_do_nothing(index_elements=["key"]))
        session.commit()


def _translate_misses(pending, texts, sources, target, glossary, protected_terms, deadline):
    plans = {}
    groups = defaultdict(list)
    for key, index in pending.items():
        source = sources[index]
        parts = legal_parts(texts[index], source, target, glossary, protected_terms)
        plan = [piece for _, piece in parts]
        plans[key] = plan
        for position, (translate, piece) in enumerate(parts):
            body = piece.strip()
            if translate and any(character.isalpha() for character in body):
                leading = piece[:len(piece) - len(piece.lstrip())]
                trailing = piece[len(piece.rstrip()):]
                groups[source].append((plan, position, leading, body, trailing))

    for source, items in groups.items():
        locations = defaultdict(list)
        for plan, position, leading, body, trailing in items:
            locations[body].append((plan, position, leading, trailing))
        bodies = sorted(locations, key=len)
        for start in range(0, len(bodies), 3):
            check_deadline(deadline)
            batch = bodies[start:start + 3]
            translated = translation_service.translate_batch(batch, target, source, deadline=deadline)
            if len(translated) != len(batch) or any(not item.strip() for item in translated):
                raise TranslationUnavailable("Incomplete translation batch.")
            for body, output in zip(batch, translated):
                for plan, position, leading, trailing in locations[body]:
                    plan[position] = leading + output + trailing
    return {key: "".join(parts) for key, parts in plans.items()}


def _work(bind, user_id, metadata, index_keys, texts, sources, target, glossary, terms, deadline):
    check_deadline(deadline)
    if bind is None:
        return _translate_misses(index_keys, texts, sources, target, glossary, terms, deadline)
    # An earlier queued request may have translated overlapping inputs.
    stored = _read(bind, user_id, metadata)
    pending = {key: index for index, key in index_keys.items() if key not in stored}
    if pending:
        completed = _translate_misses(pending, texts, sources, target, glossary, terms, deadline)
        check_deadline(deadline)
        timestamp = datetime.now(timezone.utc)
        _write(bind, [
            {**metadata[key], "translated_text": text, "created_at": timestamp}
            for key, text in completed.items()
        ])
        stored.update(completed)
    return stored


def _submit(key, work, limit):
    with _INFLIGHT_LOCK:
        existing = _INFLIGHT.get(key)
        if existing is not None:
            return existing
        if len(_INFLIGHT) >= limit:
            raise TranslationBusy("The local translation queue is full.")
        future = _WORKER.submit(work)
        _INFLIGHT[key] = future

    def clear(completed):
        with _INFLIGHT_LOCK:
            if _INFLIGHT.get(key) is completed:
                del _INFLIGHT[key]

    future.add_done_callback(clear)
    return future


def translate_cached(bind, user_id, texts, target, source="auto", protected_terms=()):
    started = perf_counter()
    settings = get_settings()
    deadline = monotonic() + settings.TRANSLATION_TIMEOUT_SECONDS
    sources = resolve_sources(texts, target, source)
    indices = [index for index, language in enumerate(sources) if language != target]
    output = list(texts)
    if not indices:
        return output

    glossary = load_glossary()
    terms = sorted(set(protected_terms))
    runtime = _runtime_versions()
    identities = {language: checkpoint_identity(direction_for(language, target)) for language in {sources[i] for i in indices}}
    index_keys = {}
    metadata = {}
    for index in indices:
        language = sources[index]
        model, revision, _ = identities[language]
        source_hash = digest(texts[index])
        key = digest(serialized([
            _CACHE_FORMAT, user_id, source_hash, language, target, model, revision, runtime, glossary.version, terms,
        ]))
        index_keys[index] = key
        metadata[key] = {
            "key": key, "user_id": user_id, "source_hash": source_hash, "source_language": language,
            "target_language": target, "model_name": model, "model_version": revision,
            "glossary_version": glossary.version,
        }

    try:
        stored = {} if bind is None else _read(bind, user_id, metadata)
        missing = len(metadata) - len(stored)
        if missing:
            check_deadline(deadline)
            work = partial(_work, bind, user_id, metadata, index_keys, texts, sources, target, glossary, terms, deadline)
            future = _submit((bind, frozenset(metadata)), work, settings.TRANSLATION_MAX_PENDING)
            try:
                stored = future.result(timeout=max(0.0, deadline - monotonic()))
            except TimeoutError:
                raise TranslationTimedOut("Translation exceeded its time budget.") from None
        check_deadline(deadline)
    except SQLAlchemyError as error:
        logger.warning("Translation cache unavailable ({})", type(error).__name__)
        raise TranslationUnavailable("The translation cache is unavailable.") from None

    logger.debug("Local translation target={} cache_hits={} misses={} elapsed_ms={:.1f}",
                 target, len(metadata) - missing, missing, (perf_counter() - started) * 1000)
    for index, key in index_keys.items():
        output[index] = stored[key]
    return output
