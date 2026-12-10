"""
Test script for MultilingualEmbeddingService (BAAI/bge-m3).

Run from the backend_fastapi directory:

    python scripts/test_multilingual_embeddings.py

Checks:
  1. Correct embedding dimension (1024)
  2. No NaN or Inf values
  3. Successful inference for English, Tamil and Hindi
  4. L2 norm is 1.0 (vectors are normalised)
  5. Empty / whitespace input returns []
  6. embed_with_meta returns correct provenance metadata
  7. Cross-language similarity: Tamil/Hindi legal query vs English document
     should produce a positive cosine similarity score
  8. Consistent re-encoding (same input produces same vector)
"""

import sys
import os
import math

# Force UTF-8 output on Windows so Tamil/Hindi characters print correctly
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from app.services.multilingual_embedding_service import (
    multilingual_embedding_service as svc,
    EXPECTED_DIM,
)

# ---------------------------------------------------------------------------
# Test sentences
# ---------------------------------------------------------------------------

SENTENCES = {
    "English": (
        "The Supreme Court of India held that the right to life under Article 21 "
        "of the Constitution includes the right to live with dignity."
    ),
    "Tamil": (
        "\u0b87\u0ba8\u0bcd\u0ba4\u0bbf\u0baf \u0b89\u0b9a\u0bcd\u0b9a "
        "\u0ba8\u0bc0\u0ba4\u0bbf\u0bae\u0ba9\u0bcd\u0bb1\u0bae\u0bcd "
        "\u0b85\u0bb0\u0b9a\u0bbf\u0baf\u0bb2\u0bae\u0bc8\u0baa\u0bcd\u0baa\u0bbf\u0ba9\u0bcd "
        "21\u0bb5\u0ba4\u0bc1 \u0baa\u0bbf\u0bb0\u0bbf\u0bb5\u0bbf\u0ba9\u0bcd \u0b95\u0bc0\u0bb4\u0bcd "
        "\u0b89\u0baf\u0bbf\u0bb0\u0bcd \u0bb5\u0bbe\u0bb4\u0bc1\u0bae\u0bcd "
        "\u0b89\u0bb0\u0bbf\u0bae\u0bc8 \u0bae\u0ba9\u0bbf\u0ba4 "
        "\u0b95\u0ba3\u0bcd\u0ba3\u0bbf\u0baf\u0ba4\u0bcd\u0ba4\u0bc1\u0b9f\u0ba9\u0bcd "
        "\u0bb5\u0bbe\u0bb4\u0bc1\u0bae\u0bcd \u0b89\u0bb0\u0bbf\u0bae\u0bc8\u0baf\u0bc8 "
        "\u0b89\u0bb3\u0bcd\u0bb3\u0b9f\u0b95\u0bcd\u0b95\u0bbf\u0baf\u0ba4\u0bc1 "
        "\u0b8e\u0ba9\u0bcd\u0bb1\u0bc1 \u0ba4\u0bc0\u0bb0\u0bcd\u0baa\u0bcd\u0baa\u0bb3\u0bbf\u0ba4\u0bcd\u0ba4\u0ba4\u0bc1."
    ),
    "Hindi": (
        "\u092d\u093e\u0930\u0924 \u0915\u0947 \u0938\u0930\u094d\u0935\u094b\u0926\u094d\u091a "
        "\u0928\u094d\u092f\u093e\u092f\u093e\u0932\u092f \u0928\u0947 "
        "\u0938\u0902\u0935\u093f\u0927\u093e\u0928 \u0915\u0947 "
        "\u0905\u0928\u0941\u091a\u094d\u091b\u0947\u0926 21 \u0915\u0947 \u0924\u0939\u0924 "
        "\u091c\u0940\u0935\u0928 \u0915\u0947 \u0905\u0927\u093f\u0915\u093e\u0930 \u092e\u0947\u0902 "
        "\u0938\u092e\u094d\u092e\u093e\u0928 \u0915\u0947 \u0938\u093e\u0925 \u091c\u0940\u0928\u0947 "
        "\u0915\u093e \u0905\u0927\u093f\u0915\u093e\u0930 \u0936\u093e\u092e\u093f\u0932 \u0939\u0948, "
        "\u092f\u0939 \u0928\u093f\u0930\u094d\u0923\u092f \u0926\u093f\u092f\u093e\u0964"
    ),
    "Tamil query": (
        "\u0b89\u0b9a\u0bcd\u0b9a \u0ba8\u0bc0\u0ba4\u0bbf\u0bae\u0ba9\u0bcd\u0bb1\u0bae\u0bcd "
        "\u0b85\u0b9f\u0bbf\u0baa\u0bcd\u0baa\u0b9f\u0bc8 \u0b89\u0bb0\u0bbf\u0bae\u0bc8\u0b95\u0bb3\u0bcd "
        "\u0ba4\u0bc0\u0bb0\u0bcd\u0baa\u0bcd\u0baa\u0bc1"
    ),
    "Hindi query": (
        "\u092e\u094c\u0932\u093f\u0915 \u0905\u0927\u093f\u0915\u093e\u0930 "
        "\u0938\u0930\u094d\u0935\u094b\u0926\u094d\u091a \u0928\u094d\u092f\u093e\u092f\u093e\u0932\u092f "
        "\u0928\u093f\u0930\u094d\u0923\u092f"
    ),
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _norm(v: list) -> float:
    return float(np.linalg.norm(np.array(v)))


def _cosine(a: list, b: list) -> float:
    va, vb = np.array(a), np.array(b)
    denom = np.linalg.norm(va) * np.linalg.norm(vb)
    return float(np.dot(va, vb) / denom) if denom > 0 else 0.0


def _all_finite(v: list) -> bool:
    return bool(np.all(np.isfinite(np.array(v))))


def _p(ok: bool, label: str, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    suffix = f"  ({detail})" if detail else ""
    print(f"[{status}] {label}{suffix}")


# ---------------------------------------------------------------------------
# Test runner
# ---------------------------------------------------------------------------

def run_tests() -> None:
    results: dict[str, bool] = {}
    embeddings: dict[str, list] = {}

    print("=" * 60)
    print(f"Model : {svc.model_name}")
    print(f"Expect: {EXPECTED_DIM}-dim L2-normalised vectors")
    print("=" * 60)

    # ── Test 1: empty / whitespace input ────────────────────────────
    tag = "Empty input returns []"
    try:
        assert svc.embed("") == []
        assert svc.embed("   ") == []
        _p(True, tag)
        results[tag] = True
    except AssertionError as exc:
        _p(False, tag, str(exc))
        results[tag] = False

    # ── Test 2: per-language embedding ──────────────────────────────
    for lang, sentence in SENTENCES.items():
        tag_dim  = f"{lang} - correct dimension ({EXPECTED_DIM})"
        tag_fin  = f"{lang} - no NaN/Inf"
        tag_norm = f"{lang} - L2 norm = 1.0"

        try:
            vec = svc.embed(sentence)
            embeddings[lang] = vec

            ok_dim = len(vec) == EXPECTED_DIM
            _p(ok_dim, tag_dim, f"got {len(vec)}")
            results[tag_dim] = ok_dim

            ok_fin = _all_finite(vec)
            _p(ok_fin, tag_fin)
            results[tag_fin] = ok_fin

            n = _norm(vec)
            ok_norm = math.isclose(n, 1.0, abs_tol=1e-5)
            _p(ok_norm, tag_norm, f"norm={n:.8f}")
            results[tag_norm] = ok_norm

        except Exception as exc:
            _p(False, f"{lang} inference", str(exc))
            results[tag_dim] = results[tag_fin] = results[tag_norm] = False

    # ── Test 3: embed_with_meta provenance ───────────────────────────
    tag = "embed_with_meta - correct metadata"
    try:
        meta = svc.embed_with_meta(SENTENCES["English"])
        assert meta["model"] == svc.model_name
        assert meta["dim"] == EXPECTED_DIM
        assert meta["normalised"] is True
        assert isinstance(meta["truncated"], bool)
        assert len(meta["embedding"]) == EXPECTED_DIM
        _p(True, tag)
        results[tag] = True
    except AssertionError as exc:
        _p(False, tag, str(exc))
        results[tag] = False

    # ── Test 4: cross-language similarity ───────────────────────────
    print()
    print("Cross-language cosine similarity (vs English document):")
    en_vec = embeddings.get("English", [])
    if en_vec:
        for lang, vec in embeddings.items():
            if lang == "English" or not vec:
                continue
            sim = _cosine(en_vec, vec)
            tag = f"Cross-lang {lang} > 0"
            ok = sim > 0
            _p(ok, f"  {lang}", f"cosine={sim:.4f}")
            results[tag] = ok

    # ── Test 5: consistent re-encoding ──────────────────────────────
    tag = "Consistent re-encoding (same input -> same vector)"
    try:
        v1 = svc.embed(SENTENCES["English"])
        v2 = svc.embed(SENTENCES["English"])
        sim = _cosine(v1, v2)
        ok = math.isclose(sim, 1.0, abs_tol=1e-5)
        _p(ok, tag, f"cosine={sim:.8f}")
        results[tag] = ok
    except Exception as exc:
        _p(False, tag, str(exc))
        results[tag] = False

    # ── Summary ─────────────────────────────────────────────────────
    print()
    print("=" * 60)
    passed = sum(results.values())
    total  = len(results)
    print(f"Results: {passed}/{total} passed")
    if passed == total:
        print("All tests passed.")
    else:
        print("Failed tests:")
        for k, v in results.items():
            if not v:
                print(f"  - {k}")
    print("=" * 60)

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    run_tests()
