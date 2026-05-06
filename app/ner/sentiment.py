"""
Bilingual sentiment analysis for tourism reviews (FR / AR / Darija).

Uses keyword matching with context-aware scoring.
"""

from __future__ import annotations

import re
from typing import Literal

from app.ner.gazetteers import get_lexicon

Sentiment = Literal["positif", "négatif", "neutre", "mixte", "inconnu"]

_NEGATION_FR = re.compile(
    r"\b(ne\s+.*?\s+pas|n'.*?\s+pas|pas|aucun|jamais|rien)\b", re.I
)
_NEGATION_AR = re.compile(r"(ما\s|ماشي|مش|لا\s)")


def analyze_sentiment(text: str) -> tuple[Sentiment, float]:
    """Return (label, score) where score is in [-1, 1]."""
    if not text or not text.strip():
        return "inconnu", 0.0

    lex = get_lexicon()
    sw = lex.get("sentiment_words", {})
    pos_fr = sw.get("positive_fr", [])
    pos_ar = sw.get("positive_ar", [])
    neg_fr = sw.get("negative_fr", [])
    neg_ar = sw.get("negative_ar", [])

    t = text.lower()
    pos_count = 0
    neg_count = 0

    for w in pos_fr + pos_ar:
        if w.lower() in t or w in text:
            pos_count += 1
    for w in neg_fr + neg_ar:
        if w.lower() in t or w in text:
            neg_count += 1

    if _NEGATION_FR.search(t) or _NEGATION_AR.search(text):
        pos_count, neg_count = neg_count, pos_count

    total = pos_count + neg_count
    if total == 0:
        return "neutre", 0.0

    score = (pos_count - neg_count) / total

    if pos_count > 0 and neg_count > 0:
        label: Sentiment = "mixte"
    elif score > 0:
        label = "positif"
    elif score < 0:
        label = "négatif"
    else:
        label = "neutre"

    return label, round(score, 2)
