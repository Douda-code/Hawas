"""
Darija / Arabizi praise and intensifier phrases — rule-based span layer.

Adds SENTIMENT spans (lexical cues) when they do not overlap existing
gazetteer/transformer entities (avoids clashing with e.g. SITE « Djémila »).
"""

from __future__ import annotations

import re

from app.schemas import ExtractedEntity

_NO_EXTEND_L = r"(?<![0-9A-Za-z\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF])"
_NO_EXTEND_R = r"(?![0-9A-Za-z\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF])"


def _alt_group(*forms: str) -> str:
    return "|".join(re.escape(f) for f in forms)


_SENTIMENT_GROUPS: list[tuple[str, str]] = [
    (
        _alt_group(
            "مزيانين",
            "مزيانة",
            "مزيين",
            "مزيان",
            "mzyanin",
            "mzyana",
            "mziane",
            "mzyan",
            "mzyān",
        ),
        "mzyan — bien / beau (darija)",
    ),
    (
        _alt_group("بزاف", "bzaf"),
        "bzaf — beaucoup / très",
    ),
    (
        _alt_group("رائع", "رايع", "رائعة", "رايعة", "raye3", "rayeḥ", "rayeh", "raye7", "ray3a", "rayaa"),
        "raye3 — génial / magnifique",
    ),
    (
        _alt_group("زوينة", "زوين", "zwina", "zwine", "zwin"),
        "zwin — beau / chouette",
    ),
    (
        _alt_group("هايلة", "هايل", "hayla", "haaila", "haail", "haile"),
        "hayl — formidable",
    ),
    (
        _alt_group("واعرة", "واعر", "waa3ra", "wa3ra", "w3ra"),
        "wa3r — impressionnant",
    ),
    (
        _alt_group("jamila", "jamil", "jmila", "jmil", "djamil"),
        "jamil — beau (arabizi)",
    ),
    (
        _alt_group(
            "مذهل",
            "مذهلة",
            "مذهلين",
            "مدهش",
            "مدهشة",
            "مبهر",
            "مبهرة",
            "mudhil",
            "mudhhil",
            "mudhhel",
            "moudhhil",
            "modhil",
            "mudhish",
            "mdehch",
            "mudhech",
            "mbher",
            "moubhir",
        ),
        "mudhhil — impressionnant / stupéfiant",
    ),
    (
        _alt_group(
            "خلاب",
            "خلابة",
            "خلّاب",
            "khallab",
            "khllab",
            "manzar khallab",
            "منظر خلاب",
        ),
        "khallab — à couper le souffle (paysage)",
    ),
    (
        _alt_group(
            "استثنائي",
            "استثنائية",
            "exceptionnel",
            "exceptionnelle",
            "isti9nai",
            "isti3nai",
            "exceptional",
        ),
        "exceptionnel — hors du commun",
    ),
    (
        _alt_group("عظيم", "عظيمة", "3DHIM", "3dhim", "dhim", "azeem", "a3dhim"),
        "a3dhim — grand / superbe",
    ),
]

_COMPILED: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            rf"{_NO_EXTEND_L}({alts}){_NO_EXTEND_R}",
            re.IGNORECASE,
        ),
        gloss,
    )
    for alts, gloss in _SENTIMENT_GROUPS
]


def _overlaps_occupied(start: int, end: int, occupied: list[tuple[int, int]]) -> bool:
    for s, e in occupied:
        if not (end <= s or start >= e):
            return True
    return False


def append_sentiment_lexicon_entities(
    text: str,
    entities: list[ExtractedEntity],
) -> list[ExtractedEntity]:
    """Return *entities* plus non-overlapping SENTIMENT spans from the darija lexicon."""
    occupied = [(e.start, e.end) for e in entities]
    hits: list[tuple[int, int, str, str]] = []

    for rx, gloss in _COMPILED:
        for m in rx.finditer(text):
            if m.lastindex is None:
                continue
            s, e = m.start(1), m.end(1)
            word = text[s:e]
            if not word.strip():
                continue
            hits.append((s, e, word, gloss))

    hits.sort(key=lambda t: (-(t[1] - t[0]), t[0]))
    picked: list[tuple[int, int, str, str]] = []
    for s, e, word, gloss in hits:
        if any(not (e <= ps or s >= pe) for ps, pe, _, _ in picked):
            continue
        picked.append((s, e, word, gloss))

    out = list(entities)
    for s, e, word, gloss in sorted(picked, key=lambda t: t[0]):
        if _overlaps_occupied(s, e, occupied):
            continue
        out.append(
            ExtractedEntity(
                start=s,
                end=e,
                word=word,
                label="SENTIMENT",
                normalized=gloss,
                low_confidence=False,
            ),
        )
        occupied.append((s, e))

    return out


# Backward-compatible name for older code / mixed hot-reload state
append_opinion_lexicon_entities = append_sentiment_lexicon_entities
