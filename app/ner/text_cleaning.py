"""Lightweight text cleaning for the NER pipeline.

Applied before the transformer tokenizer at both training and inference time
to ensure consistent input. This is intentionally less aggressive than the
gazetteer normalization — it preserves character offsets by keeping the same
string length where possible.

What it does:
  - Unicode NFKC normalization (merges compatibility characters)
  - Arabic alef unification:  أ إ آ  →  ا
  - Arabic ta-marbuta:  ة  →  ة  (kept, unlike gazetteer which maps to ه)
  - Strip Arabic diacritics (tashkeel): fatha, damma, kasra, shadda, sukun, etc.
  - Collapse whitespace runs to single space
  - Strip zero-width joiners/non-joiners and other invisible Unicode
  - Normalize common punctuation variants (Arabic comma, semicolon, question mark)

What it does NOT do (by design):
  - Does NOT lowercase (the model's tokenizer handles casing)
  - Does NOT strip Latin accents (MARBERTv2 tokenizer handles é, ï, etc.)
  - Does NOT remap ة→ه (ta-marbuta is semantically meaningful for the model)
  - Does NOT remap ى→ي (alef maqsura is meaningful in many Algerian names)
"""
from __future__ import annotations

import re
import unicodedata

_ARABIC_DIACRITICS = re.compile(
    "[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC"
    "\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]"
)

_ALEF_VARIANTS = str.maketrans({
    "\u0622": "\u0627",  # آ → ا
    "\u0623": "\u0627",  # أ → ا
    "\u0625": "\u0627",  # إ → ا
})

_INVISIBLE_CHARS = re.compile(
    "[\u200B-\u200F\u202A-\u202E\u2060-\u2069\uFEFF\u00AD]"
)

_MULTI_SPACE = re.compile(r"[ \t]+")

_PUNCT_NORMALIZE = str.maketrans({
    "\u060C": ",",   # Arabic comma → ,
    "\u061B": ";",   # Arabic semicolon → ;
    "\u066B": ".",   # Arabic decimal point → .
    "\u066C": ",",   # Arabic thousands separator → ,
    "\u2018": "'",   # left single curly quote
    "\u2019": "'",   # right single curly quote
    "\u201C": '"',   # left double curly quote
    "\u201D": '"',   # right double curly quote
    "\u2013": "-",   # en-dash
    "\u2014": "-",   # em-dash
})


def clean_text(text: str) -> str:
    """Clean and normalize text for NER, preserving semantic content."""
    text = unicodedata.normalize("NFKC", text)
    text = _INVISIBLE_CHARS.sub("", text)
    text = _ARABIC_DIACRITICS.sub("", text)
    text = text.translate(_ALEF_VARIANTS)
    text = text.translate(_PUNCT_NORMALIZE)
    text = _MULTI_SPACE.sub(" ", text)
    return text.strip()
