"""
Auto-annotation engine, entity pattern building, text normalization,
quality filtering, and sentence splitting.
"""
from __future__ import annotations

import re
import unicodedata

from .config import ARABIC_RE

# ═══════════════════════════════════════════════════════════════════════════════
# Entity pattern building
# ═══════════════════════════════════════════════════════════════════════════════

def build_entity_patterns(catalog, wilayas, lexicon):
    """Build (string, label) patterns sorted longest-first."""
    patterns: list[tuple[str, str]] = []
    wilaya_names = set()

    for w in wilayas:
        wilaya_names.add(w["name_fr"].lower())
        wilaya_names.add(w["name_ar"])
        patterns.append((w["name_fr"], "WILAYA"))
        patterns.append((w["name_ar"], "WILAYA"))
        for alias in w.get("aliases") or []:
            if alias and alias.lower() not in wilaya_names:
                wilaya_names.add(alias.lower())
                patterns.append((alias, "WILAYA"))

    for site in catalog:
        patterns.append((site["name_fr"], "SITE"))
        patterns.append((site["name_ar"], "SITE"))
        for alias in site.get("aliases", []):
            if alias and alias.lower() not in wilaya_names:
                patterns.append((alias, "SITE"))

    for t in lexicon["site_types"]:
        patterns.append((t["fr"], "TYPE"))
        patterns.append((t["ar"], "TYPE"))
        for kw in t.get("keywords_fr", []):
            if len(kw) > 3:
                patterns.append((kw, "TYPE"))
        for kw in t.get("keywords_ar", []):
            if len(kw) > 3:
                patterns.append((kw, "TYPE"))

    for p in lexicon["periods"]:
        patterns.append((p["fr"], "PERIOD"))
        patterns.append((p["ar"], "PERIOD"))
        for kw in p.get("keywords_fr", []):
            if len(kw) > 4:
                patterns.append((kw, "PERIOD"))
        for kw in p.get("keywords_ar", []):
            if len(kw) > 3:
                patterns.append((kw, "PERIOD"))
        for kw in p.get("keywords_darija", []):
            if len(kw) > 3:
                patterns.append((kw, "PERIOD"))

    for d in lexicon["descriptors"]["fr"]:
        if len(d) > 3:
            patterns.append((d, "ATTR"))
    for d in lexicon["descriptors"]["ar"]:
        if len(d) > 2:
            patterns.append((d, "ATTR"))
    for d in lexicon["descriptors"].get("darija", []):
        if len(d) > 2:
            patterns.append((d, "ATTR"))

    _LABEL_PRIORITY = {"SITE": 0, "WILAYA": 1, "TYPE": 2, "PERIOD": 3, "ATTR": 4}
    patterns.sort(key=lambda x: -len(x[0]))
    seen: dict[str, int] = {}
    unique: list[tuple[str, str]] = []
    for p, l in patterns:
        if not p:
            continue
        prio = _LABEL_PRIORITY.get(l, 99)
        prev = seen.get(p)
        if prev is None:
            seen[p] = len(unique)
            unique.append((p, l))
        elif prio < _LABEL_PRIORITY.get(unique[prev][1], 99):
            unique[prev] = (p, l)
    return unique


# ═══════════════════════════════════════════════════════════════════════════════
# Normalization helpers
# ═══════════════════════════════════════════════════════════════════════════════

_ANNO_ARABIC_DIACRITICS = re.compile(
    "[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC"
    "\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]"
)
_ANNO_APOSTROPHE = re.compile(r"['\u2018\u2019\u02BC\u0060\u00B4]")
_ANNO_AR_REPLACE = {
    "\u0622": "\u0627", "\u0623": "\u0627", "\u0625": "\u0627",
    "\u0629": "\u0647", "\u0649": "\u064A",
}


def _build_norm_mapping(text: str) -> tuple[str, list[int]]:
    """
    Normalize text for annotation matching and return (norm_text, orig_positions).
    orig_positions[i] = original string index that produced normalized char i.
    Handles: Arabic diacritics, alef/ta-marbuta/ya normalization,
    apostrophe variants, Latin accents, and case folding.
    """
    result: list[str] = []
    orig_pos: list[int] = []
    for i, ch in enumerate(text):
        if _ANNO_ARABIC_DIACRITICS.match(ch):
            continue
        ch = _ANNO_AR_REPLACE.get(ch, ch)
        if _ANNO_APOSTROPHE.match(ch):
            ch = "'"
        decomposed = unicodedata.normalize("NFKD", ch)
        base_chars = [c for c in decomposed if not unicodedata.combining(c)]
        for bc in base_chars:
            result.append(bc.lower())
            orig_pos.append(i)
    return "".join(result), orig_pos


_ARABIC_LETTER_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_AR_PREPOSITION_PREFIXES = set("لبوفك")


def _is_anno_word_boundary(text_norm: str, pos: int, is_start: bool = True) -> bool:
    """
    Check word boundary in normalized text.
    For the start of a match, allows a single Arabic preposition prefix
    (ل ب و ف ك) so "لتيبازة" still matches "تيبازة".
    """
    if pos <= 0 or pos >= len(text_norm):
        return True
    before = text_norm[pos - 1]
    after = text_norm[pos]
    b_alpha = before.isalnum() or bool(_ARABIC_LETTER_RE.match(before))
    a_alpha = after.isalnum() or bool(_ARABIC_LETTER_RE.match(after))
    if not (b_alpha and a_alpha):
        return True
    if is_start and bool(_ARABIC_LETTER_RE.match(after)):
        if before in _AR_PREPOSITION_PREFIXES:
            if pos <= 1 or not (text_norm[pos - 2].isalnum() or
                                bool(_ARABIC_LETTER_RE.match(text_norm[pos - 2]))):
                return True
    return False


# ═══════════════════════════════════════════════════════════════════════════════
# Ambiguous-pattern and tourism-context gating
# ═══════════════════════════════════════════════════════════════════════════════

_AMBIGUOUS_PATTERN_LABELS: frozenset[tuple[str, str]] | None = None
_TOURISM_CONTEXT_NORMS: frozenset[str] | None = None


def _ambiguous_pattern_labels() -> frozenset[tuple[str, str]]:
    """(normalized_pattern, label) pairs that need nearby tourism context."""
    global _AMBIGUOUS_PATTERN_LABELS
    if _AMBIGUOUS_PATTERN_LABELS is None:
        pairs: list[tuple[str, str]] = []
        for surface, lab in (
            ("جميلة", "SITE"),
            ("سعيدة", "WILAYA"),
            ("عين", "TYPE"),
            ("معلم", "TYPE"),
            ("تاج", "ATTR"),
        ):
            pn, _ = _build_norm_mapping(surface)
            if pn:
                pairs.append((pn, lab))
        _AMBIGUOUS_PATTERN_LABELS = frozenset(pairs)
    return _AMBIGUOUS_PATTERN_LABELS


def _tourism_context_norms() -> frozenset[str]:
    global _TOURISM_CONTEXT_NORMS
    if _TOURISM_CONTEXT_NORMS is None:
        raw = (
            "سياحة", "سياحي", "زيارة", "تراث", "أثري", "آثار", "موقع", "معلم",
            "ولاية", "جامع", "قصر", "متحف", "صحراء", "طاسيلي", "روماني",
            "إسلامي", "عثماني", "قديم", "مدينة", "أثر", "حمادة", "واحة",
            "تصنيف", "العالمي", "يونسكو", "حماده", "اثار",
            "tourisme", "patrimoine", "monument", "mosquée", "mosquee",
            "visite", "voyage", "UNESCO", "roman", "archéologique",
            "archaeological", "heritage", "travel", "wilaya", "kasbah",
            "fort", "museum", "Sahara", "Algérie", "Algeria", "site",
            "djemila", "timgad", "tipaza", "casbah", "sétif", "setif",
        )
        norms: set[str] = set()
        for phrase in raw:
            n, _ = _build_norm_mapping(phrase)
            if len(n) >= 3:
                norms.add(n)
        _TOURISM_CONTEXT_NORMS = frozenset(norms)
    return _TOURISM_CONTEXT_NORMS


def _has_tourism_context_window(
    text_norm: str, norm_start: int, norm_end: int, radius: int = 72,
) -> bool:
    """True if a tourism cue appears near the match in normalized text."""
    lo = max(0, norm_start - radius)
    hi = min(len(text_norm), norm_end + radius)
    window = text_norm[lo:hi]
    return any(kw in window for kw in _tourism_context_norms())


# ═══════════════════════════════════════════════════════════════════════════════
# Auto-annotate
# ═══════════════════════════════════════════════════════════════════════════════

def auto_annotate(text: str, patterns: list[tuple[str, str]]) -> list[dict]:
    """
    Annotate text with entity patterns using normalized matching.
    Handles diacritics, apostrophe variants, and case differences.
    Requires word boundaries so "Alger" won't match inside "Algérie".
    Patterns must be sorted longest-first for correct greedy behavior.
    """
    text_norm, norm_to_orig = _build_norm_mapping(text)
    occupied: set[int] = set()
    entities: list[dict] = []

    for pattern, label in patterns:
        pat_norm, _ = _build_norm_mapping(pattern)
        if not pat_norm:
            continue
        start = 0
        while True:
            idx = text_norm.find(pat_norm, start)
            if idx == -1:
                break
            norm_end = idx + len(pat_norm)

            if not _is_anno_word_boundary(text_norm, idx, is_start=True) or \
               not _is_anno_word_boundary(text_norm, norm_end, is_start=False):
                start = idx + 1
                continue

            if (pat_norm, label) in _ambiguous_pattern_labels():
                if not _has_tourism_context_window(text_norm, idx, norm_end):
                    start = idx + 1
                    continue

            orig_start = norm_to_orig[idx]
            if norm_end < len(norm_to_orig):
                orig_end = norm_to_orig[norm_end]
            else:
                orig_end = len(text)

            span_range = set(range(orig_start, orig_end))
            if not span_range & occupied:
                entities.append({
                    "start": orig_start, "end": orig_end,
                    "label": label, "word": text[orig_start:orig_end],
                })
                occupied.update(span_range)
            start = idx + 1

    entities.sort(key=lambda e: e["start"])
    return entities


# ═══════════════════════════════════════════════════════════════════════════════
# Sentence splitting and quality filters
# ═══════════════════════════════════════════════════════════════════════════════

def split_sentences(text: str) -> list[str]:
    sents = re.split(r"(?<=[.!?؟])\s+", text)
    return [s.strip() for s in sents if len(s.strip()) > 30]


def quality_filter(
    entities: list[dict], text_len: int, *, relaxed: bool = False,
) -> bool:
    """
    Reject low-confidence auto-annotations.
    relaxed=True (scraped text): allow TYPE/PERIOD/ATTR-only rows; slightly lower
    coverage floor. Strict mode keeps the SITE/WILAYA gate for synthetic-like flows.
    """
    if not entities:
        return False
    total_entity_chars = sum(e["end"] - e["start"] for e in entities)
    min_single = 4 if relaxed else 5
    if len(entities) == 1 and total_entity_chars < min_single:
        return False
    cov_floor = 0.03 if relaxed else 0.05
    if text_len > 0 and (total_entity_chars / text_len) < cov_floor:
        return False
    if not relaxed:
        labels = {e["label"] for e in entities}
        if not labels & {"SITE", "WILAYA"}:
            return False
    return True


def prune_scraped_type_attr(entities: list[dict], text: str) -> list[dict]:
    """
    Remove overly short or invalid entity spans from scraped auto-labels.
    Applies per-label minimum lengths and a universal floor of 2 chars.
    """
    out: list[dict] = []
    for e in entities:
        lab = e.get("label")
        s_, e_ = int(e["start"]), int(e["end"])
        if s_ < 0 or e_ > len(text) or s_ >= e_:
            continue
        span = text[s_:e_]
        n = len(span.strip())
        if n < 2:
            continue
        if lab == "ATTR" and n < 5:
            continue
        if lab == "TYPE" and n <= 2:
            continue
        out.append(e)
    return out
