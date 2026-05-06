"""Semantic similarity fallback for low-confidence ATTR and PERIOD entities.

When the transformer predicts an ATTR or PERIOD entity with low confidence,
this module checks whether the predicted span is semantically close to any
known keyword from the tourism lexicon.  If the similarity is above a threshold
the entity is kept; otherwise it is dropped as likely noise.

The embedding model is lazy-loaded on first use and cached for the process
lifetime.  Known-keyword embeddings are precomputed once at load time.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

_SBERT_MODEL: SentenceTransformer | None = None
_SBERT_LOADED = False

_KNOWN_ATTR_EMBEDDINGS: np.ndarray | None = None
_KNOWN_PERIOD_EMBEDDINGS: np.ndarray | None = None
_KNOWN_ATTR_WORDS: list[str] = []
_KNOWN_PERIOD_WORDS: list[str] = []

SIMILARITY_THRESHOLD = 0.55

SBERT_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def _load_sbert() -> bool:
    global _SBERT_MODEL, _SBERT_LOADED
    global _KNOWN_ATTR_EMBEDDINGS, _KNOWN_PERIOD_EMBEDDINGS
    global _KNOWN_ATTR_WORDS, _KNOWN_PERIOD_WORDS

    if _SBERT_LOADED:
        return _SBERT_MODEL is not None
    _SBERT_LOADED = True

    try:
        from sentence_transformers import SentenceTransformer
        _SBERT_MODEL = SentenceTransformer(SBERT_MODEL_NAME)
    except Exception:
        logger.warning("Could not load sentence-transformers model %s", SBERT_MODEL_NAME, exc_info=True)
        return False

    try:
        import json
        lexicon_path = Path(__file__).resolve().parent.parent.parent / "data" / "tourism_lexicon.json"
        if not lexicon_path.exists():
            logger.warning("tourism_lexicon.json not found for semantic fallback")
            return True
        lex = json.loads(lexicon_path.read_text(encoding="utf-8"))

        _KNOWN_ATTR_WORDS = lex.get("descriptors", {}).get("fr", []) + lex.get("descriptors", {}).get("ar", [])
        if _KNOWN_ATTR_WORDS:
            _KNOWN_ATTR_EMBEDDINGS = _SBERT_MODEL.encode(_KNOWN_ATTR_WORDS, convert_to_numpy=True, normalize_embeddings=True)

        period_words: list[str] = []
        for p in lex.get("periods", []):
            period_words.append(p["fr"])
            period_words.append(p["ar"])
            period_words.extend(p.get("keywords_fr", []))
            period_words.extend(p.get("keywords_ar", []))
        _KNOWN_PERIOD_WORDS = period_words
        if _KNOWN_PERIOD_WORDS:
            _KNOWN_PERIOD_EMBEDDINGS = _SBERT_MODEL.encode(_KNOWN_PERIOD_WORDS, convert_to_numpy=True, normalize_embeddings=True)

        logger.info(
            "Semantic fallback ready: %d ATTR keywords, %d PERIOD keywords",
            len(_KNOWN_ATTR_WORDS), len(_KNOWN_PERIOD_WORDS),
        )
    except Exception:
        logger.warning("Failed to precompute keyword embeddings", exc_info=True)

    return True


def is_semantically_valid(span_text: str, label: str) -> bool | None:
    """Check if *span_text* is semantically close to known terms for *label*.

    Returns True if similar enough, False if not, or None if the semantic
    model is unavailable (caller should keep the entity as-is).
    """
    if label not in ("ATTR", "PERIOD"):
        return None
    if not _load_sbert() or _SBERT_MODEL is None:
        return None

    known_embs = _KNOWN_ATTR_EMBEDDINGS if label == "ATTR" else _KNOWN_PERIOD_EMBEDDINGS
    if known_embs is None or len(known_embs) == 0:
        return None

    span_emb = _SBERT_MODEL.encode([span_text], convert_to_numpy=True, normalize_embeddings=True)
    similarities = np.dot(known_embs, span_emb.T).flatten()
    max_sim = float(similarities.max())
    return max_sim >= SIMILARITY_THRESHOLD
