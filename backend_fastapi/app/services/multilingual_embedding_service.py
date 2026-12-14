"""
Multilingual Embedding Service — BAAI/bge-m3

Produces 1024-dim L2-normalised dense vectors for English, Tamil and Hindi text.
Used exclusively for the multilingual search pipeline.

Design decisions:
- Model is loaded lazily on first call so server startup is not blocked.
- A single module-level instance is shared across all callers (singleton pattern
  matching the existing EmbeddingService / SemanticSearchService convention).
- BGE-M3 is symmetric: the same encode() call is used for both documents and
  queries — no asymmetric prefixes are applied (that is an E5 requirement, not
  BGE-M3).
- Vectors are L2-normalised before returning so cosine similarity reduces to a
  dot product and is numerically stable.
- The existing all-MiniLM-L6-v2 EmbeddingService is never imported or touched.
"""

from __future__ import annotations

import sys
from threading import Lock
from typing import Optional

import numpy as np
from loguru import logger

from app.core.config import get_settings

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EXPECTED_DIM = 1024
MAX_CHARS = 8000          # ~6 000 tokens — well within BGE-M3's 8 192-token limit
MODEL_NAME_KEY = "model"  # key used in the metadata dict returned by embed_with_meta


class MultilingualEmbeddingService:
    """
    Wrapper around BAAI/bge-m3 via sentence-transformers.

    Public API
    ----------
    embed(text)            -> list[float]  (1024-dim, L2-normalised)
    embed_with_meta(text)  -> dict         (embedding + provenance metadata)
    model_name             -> str
    expected_dim           -> int
    """

    def __init__(self) -> None:
        self._model_lock = Lock()
        self._model = None          # loaded lazily
        self._model_name: str = get_settings().MULTILINGUAL_MODEL

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def expected_dim(self) -> int:
        return EXPECTED_DIM

    # ------------------------------------------------------------------
    # Model loading
    # ------------------------------------------------------------------

    def _load_model(self):
        """Load the model once and cache it on self._model."""
        if self._model is not None:
            return
        logger.info("Loading multilingual embedding model: {}", self._model_name)
        from sentence_transformers import SentenceTransformer
        if sys.platform == "win32":
            import torch

            torch.set_num_threads(1)
        self._model = SentenceTransformer(self._model_name)
        logger.info(
            "Multilingual embedding model ready — expected output dim: {}",
            EXPECTED_DIM,
        )

    # ------------------------------------------------------------------
    # Core embedding
    # ------------------------------------------------------------------

    def embed(self, text: str) -> list[float]:
        """
        Embed *text* and return a 1024-dim L2-normalised float list.

        Returns an empty list for blank / None input.
        Raises ValueError if the model returns an unexpected dimension.
        Raises RuntimeError on model inference failure.
        """
        if not text or not text.strip():
            return []

        truncated = text.strip()[:MAX_CHARS]

        try:
            with self._model_lock:
                self._load_model()
                raw: np.ndarray = self._model.encode(
                    truncated,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
        except Exception as exc:
            logger.error("BGE-M3 inference failed ({})", type(exc).__name__)
            raise RuntimeError("BGE-M3 inference failed.") from exc

        vector: list[float] = raw.tolist()

        # Dimension guard — catch misconfiguration early
        if len(vector) != EXPECTED_DIM:
            raise ValueError(
                f"BGE-M3 returned {len(vector)}-dim vector; expected {EXPECTED_DIM}. "
                "Check model configuration."
            )

        # Sanity check — no NaN / Inf values
        if not _is_finite(raw):
            raise ValueError(
                "BGE-M3 returned a vector containing NaN or Inf values. "
                "Input text may be malformed."
            )

        return vector

    def embed_batch(self, texts: list[str]) -> np.ndarray:
        """Bounded batches for comparison of public search evidence."""
        if not texts:
            return np.empty((0, self.expected_dim), dtype=np.float32)
        with self._model_lock:
            self._load_model()
            vectors = self._model.encode([text[:MAX_CHARS] for text in texts], batch_size=4,
                                         normalize_embeddings=True, show_progress_bar=False)
        if vectors.shape != (len(texts), self.expected_dim) or not np.isfinite(vectors).all():
            raise RuntimeError("Invalid search vectors")
        return vectors

    def embed_with_meta(self, text: str) -> dict:
        """
        Embed *text* and return a dict with the vector and provenance metadata.

        Shape::

            {
                "embedding": list[float],   # 1024-dim, L2-normalised
                "model":     str,           # "BAAI/bge-m3"
                "dim":       int,           # 1024
                "normalised": bool,         # True
                "truncated": bool,          # True if input was longer than MAX_CHARS
            }

        Returns an empty embedding list (and metadata) for blank input.
        """
        if not text or not text.strip():
            return {
                "embedding": [],
                MODEL_NAME_KEY: self._model_name,
                "dim": EXPECTED_DIM,
                "normalised": True,
                "truncated": False,
            }

        was_truncated = len(text.strip()) > MAX_CHARS
        vector = self.embed(text)

        return {
            "embedding": vector,
            MODEL_NAME_KEY: self._model_name,
            "dim": len(vector),
            "normalised": True,
            "truncated": was_truncated,
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_finite(arr: np.ndarray) -> bool:
    """Return True when every element is a finite real number."""
    return bool(np.all(np.isfinite(arr)))


# ---------------------------------------------------------------------------
# Module-level singleton — import this in other services
# ---------------------------------------------------------------------------

multilingual_embedding_service = MultilingualEmbeddingService()
