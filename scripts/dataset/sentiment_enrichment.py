"""
Document-level sentiment + lexical SENTIMENT spans for JSONL training rows.

Aligns with ``docs/label_taxonomy.json`` and ``app.schemas.ExtractionResult``:
  - ``sentiment`` ∈ {positif, négatif, neutre, mixte, inconnu}
  - ``sentiment_score`` from the lexicon scorer (full text), after optional override
    of the class label from existing JSON/XLSX fields when present.

SENTIMENT entity spans use the same rules as ``append_sentiment_lexicon_entities``
(non-overlapping with existing entities).
"""
from __future__ import annotations

import sys
from pathlib import Path

# Project root (…/Hawas)
ROOT = Path(__file__).resolve().parent.parent.parent


def _ensure_root_path() -> None:
    r = str(ROOT)
    if r not in sys.path:
        sys.path.insert(0, r)


def normalize_document_sentiment(raw) -> str:
    """
    Map common English / French / Excel variants to Hawas document labels.
    Returns one of: positif, négatif, neutre, mixte, inconnu.
    """
    if raw is None:
        return "inconnu"
    s = str(raw).strip().lower()
    if not s:
        return "inconnu"
    table = {
        # French (with/without accent)
        "positif": "positif",
        "négatif": "négatif",
        "negatif": "négatif",
        "neutre": "neutre",
        "mixte": "mixte",
        "inconnu": "inconnu",
        # English (wikipedia export)
        "positive": "positif",
        "negative": "négatif",
        "neutral": "neutre",
        "mixed": "mixte",
    }
    return table.get(s, "inconnu")


def _dict_to_extracted(entities: list[dict]):
    from app.schemas import ExtractedEntity

    return [
        ExtractedEntity(
            start=e["start"],
            end=e["end"],
            word=e["word"],
            label=e["label"],
            normalized=e.get("normalized"),
            wikidata_id=e.get("wikidata_id"),
        )
        for e in entities
    ]


def _extracted_to_dicts(entities) -> list[dict]:
    out: list[dict] = []
    for e in entities:
        d = {
            "start": e.start,
            "end": e.end,
            "label": e.label,
            "word": e.word,
        }
        if getattr(e, "normalized", None):
            d["normalized"] = e.normalized
        if getattr(e, "wikidata_id", None):
            d["wikidata_id"] = e.wikidata_id
        out.append(d)
    return out


def append_sentiment_lexicon_spans(text: str, entities: list[dict]) -> list[dict]:
    """Add non-overlapping SENTIMENT spans (darija / arabizi lexicon)."""
    _ensure_root_path()
    from app.ner.sentiment_lexicon import append_sentiment_lexicon_entities

    ee = _dict_to_extracted(entities)
    ee2 = append_sentiment_lexicon_entities(text, ee)
    return _extracted_to_dicts(ee2)


def enrich_examples_with_sentiment(examples: list[dict]) -> list[dict]:
    """
    For each example: set ``sentiment``, ``sentiment_score``; merge SENTIMENT spans.
    Preserves an explicit normalized document label when provided; otherwise uses
    ``analyze_sentiment``. Score always comes from the lexicon analyzer on full text.
    """
    _ensure_root_path()
    from app.ner.sentiment import analyze_sentiment

    out: list[dict] = []
    for ex in examples:
        text = ex.get("text") or ""
        ents = list(ex.get("entities") or [])
        lex_label, lex_score = analyze_sentiment(text)
        user = normalize_document_sentiment(ex.get("sentiment"))
        doc_label = user if user != "inconnu" else lex_label
        ents2 = append_sentiment_lexicon_spans(text, ents)
        ents2.sort(key=lambda e: e["start"])
        row = {
            **ex,
            "entities": ents2,
            "sentiment": doc_label,
            "sentiment_score": float(lex_score),
        }
        out.append(row)
    return out
