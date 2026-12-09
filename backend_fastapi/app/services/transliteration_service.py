"""
Transliteration service using AI4Bharat IndicXlit.

Supports:
  - Tanglish (romanised Tamil) -> Tamil script  (target_language="ta")
  - Hinglish (romanised Hindi) -> Hindi script   (target_language="hi")

Text already in the target native script is returned unchanged.
Engines are loaded once per language and cached for the process lifetime.
"""

import re

from loguru import logger

_SUPPORTED = {"ta", "hi"}

# Per-language engine cache — populated on first use.
_engines: dict = {}


def _is_native_script(text: str, lang: str) -> bool:
    """Return True when text already contains characters from the target script."""
    script_ranges = {
        "ta": (0x0B80, 0x0BFF),  # Tamil Unicode block
        "hi": (0x0900, 0x097F),  # Devanagari Unicode block
    }
    lo, hi = script_ranges[lang]
    return any(lo <= ord(c) <= hi for c in text)


def _get_engine(lang: str):
    """Return a cached XlitEngine for *lang*, loading it on first call."""
    if lang not in _engines:
        logger.info("Loading IndicXlit engine for language: {}", lang)
        from ai4bharat.transliteration import XlitEngine
        _engines[lang] = XlitEngine(lang, beam_width=4, rescore=False)
        logger.info("IndicXlit engine ready for: {}", lang)
    return _engines[lang]


def _clean_zwj(text: str) -> str:
    """Strip zero-width joiners/non-joiners that IndicXlit appends."""
    return text.replace("\u200c", "").replace("\u200d", "").strip()


def transliterate(text: str, target_language: str) -> dict:
    """
    Transliterate *text* into *target_language* script.

    Returns a dict with keys:
        success              bool
        original_text        str
        transliterated_text  str
        target_language      str
        message              str  (only on error)
    """
    if target_language not in _SUPPORTED:
        return {
            "success": False,
            "original_text": text,
            "transliterated_text": text,
            "target_language": target_language,
            "message": (
                f"Unsupported language code '{target_language}'. "
                f"Supported: {sorted(_SUPPORTED)}"
            ),
        }

    stripped = text.strip()

    if not stripped:
        return {
            "success": True,
            "original_text": text,
            "transliterated_text": text,
            "target_language": target_language,
        }

    # Already in target script — return as-is without running the model.
    if _is_native_script(stripped, target_language):
        return {
            "success": True,
            "original_text": text,
            "transliterated_text": stripped,
            "target_language": target_language,
        }

    # Romanised input (Tanglish / Hinglish / mixed) — run IndicXlit word by word.
    try:
        engine = _get_engine(target_language)
        words = stripped.split()
        transliterated_words = []

        for word in words:
            # Preserve punctuation-only tokens unchanged.
            if re.fullmatch(r"[^\w]+", word):
                transliterated_words.append(word)
                continue

            result = engine.translit_word(word, topk=1)
            # result shape: {"hi": ["कानून"]} or {"ta": ["வணக்கம்"]}
            candidates = result.get(target_language, [])
            if candidates:
                transliterated_words.append(_clean_zwj(candidates[0]))
            else:
                transliterated_words.append(word)

        return {
            "success": True,
            "original_text": text,
            "transliterated_text": " ".join(transliterated_words),
            "target_language": target_language,
        }

    except Exception as exc:
        logger.error("Transliteration failed for lang={}: {}", target_language, exc)
        return {
            "success": False,
            "original_text": text,
            "transliterated_text": text,
            "target_language": target_language,
            "message": f"Transliteration error: {exc}",
        }
