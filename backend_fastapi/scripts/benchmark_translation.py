"""Measure offline IndicTrans2 translation and cache latency with synthetic text."""

import ctypes
from ctypes import wintypes
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from app.models.translation_cache import TranslationCache
from app.services.cached_translation_service import translate_cached


def peak_memory_mib():
    if sys.platform == "win32":
        class Counters(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("page_faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "peak_working_set", "working_set", "peak_paged_pool", "paged_pool",
                    "peak_nonpaged_pool", "nonpaged_pool", "pagefile", "peak_pagefile",
                )
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        get_memory = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
        get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        counters = Counters()
        counters.size = ctypes.sizeof(counters)
        if not get_memory(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.size):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.peak_working_set / (1024 ** 2)

    import resource

    maximum = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return maximum / (1024 ** (2 if sys.platform == "darwin" else 1))


def main():
    import torch

    torch.set_num_threads(4)
    samples = {
        "en": "The court heard both parties.",
        "ta": "நீதிமன்றம் இரு தரப்பினரையும் கேட்டது.",
        "hi": "अदालत ने दोनों पक्षों को सुना।",
    }
    scripts = {"en": (65, 122), "ta": (0x0B80, 0x0BFF), "hi": (0x0900, 0x097F)}
    pairs = [("en", "ta"), ("en", "hi"), ("ta", "en"), ("hi", "en"), ("ta", "hi"), ("hi", "ta")]
    with TemporaryDirectory() as directory:
        engine = create_engine("sqlite:///" + (Path(directory) / "translation.db").as_posix())
        try:
            TranslationCache.__table__.create(engine)
            print(f"Peak working set before inference: {peak_memory_mib():.1f} MiB", flush=True)
            long_text = "The court heard both parties. " * 7 + "\n\nThe library opens in the morning."
            for name, texts, source, target in [
                ("cold English to Tamil", [samples["en"], "The library opens in the morning."], "en", "ta"),
                ("warm long English to Tamil", [long_text], "en", "ta"),
                ("persistent cache hit", [long_text], "en", "ta"),
                *[(f"{source} to {target} with reference", [samples[source] + " Section 12(3)(a)"],
                   source, target) for source, target in pairs],
            ]:
                start = perf_counter()
                outputs = translate_cached(engine, 1, texts, target, source)
                elapsed = perf_counter() - start
                first = outputs[0]
                low, high = scripts[target]
                prose = first.replace("Section 12(3)(a)", "")
                assert any(low <= ord(character) <= high for character in prose), name
                if "with reference" in name:
                    assert "Section 12(3)(a)" in first, name
                if texts == [long_text]:
                    assert "\n\n" in first and len(first.split("\n\n")) == 2
                    assert first.count(first.split(".")[0]) >= 7, "Repeated sentences must remain in the output"
                print(f"{name}: {elapsed:.3f} s; benchmark process peak working set {peak_memory_mib():.1f} MiB", flush=True)
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
