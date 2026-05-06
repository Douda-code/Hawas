"""
ELNER-DZ integration: load the Algerian Darija/Arabizi NER dataset,
filter for tourism-relevant sentences, remap LOC -> SITE/WILAYA using
the Hawas gazetteer, and re-annotate with the Hawas annotation engine.
"""
from __future__ import annotations

import json
import random
import time
import unicodedata
import re
from pathlib import Path

from .config import DATA, ARABIC_RE, safe_print
from .templates import make_id
from .annotation import (
    auto_annotate, build_entity_patterns, prune_scraped_type_attr,
    quality_filter,
)
from .scrapers import detect_lang

ELNERDZ_PATH = DATA / "elnerdz" / "data.json"

_STRIP_ACCENTS_RE = re.compile(r"[\u0300-\u036f]")
_AR_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0610-\u061A\u0670]")


def _norm(text: str) -> str:
    """Lowercase + strip accents + strip Arabic diacritics for fuzzy matching."""
    t = unicodedata.normalize("NFKD", text)
    t = _STRIP_ACCENTS_RE.sub("", t)
    t = _AR_DIACRITICS_RE.sub("", t)
    t = t.replace("\u0622", "\u0627").replace("\u0623", "\u0627")
    t = t.replace("\u0625", "\u0627").replace("\u0629", "\u0647")
    return t.lower().strip()


def _build_tourism_keywords(catalog, wilayas, lexicon) -> set[str]:
    """Build a set of normalized tourism keywords for filtering ELNER-DZ."""
    kws: set[str] = set()

    for w in wilayas:
        for name in _wilaya_surface_names(w):
            kws.add(_norm(name))

    for site in catalog:
        kws.add(_norm(site["name_fr"]))
        kws.add(_norm(site["name_ar"]))
        for alias in site.get("aliases", []):
            if alias and len(alias) > 2:
                kws.add(_norm(alias))

    for t in lexicon.get("site_types", []):
        kws.add(_norm(t["fr"]))
        kws.add(_norm(t["ar"]))
        for kw in t.get("keywords_fr", []) + t.get("keywords_ar", []):
            if len(kw) > 3:
                kws.add(_norm(kw))

    for p in lexicon.get("periods", []):
        kws.add(_norm(p["fr"]))
        kws.add(_norm(p["ar"]))

    extra = [
        "tourisme", "patrimoine", "monument", "visite", "voyage",
        "سياحة", "تراث", "زيارة", "أثري", "موقع",
        "unesco", "kasbah", "casbah", "sahara",
    ]
    for e in extra:
        kws.add(_norm(e))

    kws.discard("")
    return kws


def _wilaya_surface_names(w: dict) -> list[str]:
    names: list[str] = [w.get("name_fr") or "", w.get("name_ar") or ""]
    for a in w.get("aliases") or []:
        if isinstance(a, str) and len(a.strip()) > 1:
            names.append(a.strip())
    return [n for n in names if n]


def _build_loc_lookup(catalog, wilayas) -> dict[str, tuple[str, str]]:
    """
    Build a normalized-name -> (hawas_label, canonical_name) map
    for remapping ELNER-DZ LOC entities to SITE or WILAYA.
    Wilaya names checked first (higher priority), then site names.
    """
    lookup: dict[str, tuple[str, str]] = {}

    for site in catalog:
        for name in [site["name_fr"], site["name_ar"]] + (site.get("aliases") or []):
            if name and len(name) > 1:
                lookup[_norm(name)] = ("SITE", site["name_fr"])

    for w in wilayas:
        for name in _wilaya_surface_names(w):
            lookup[_norm(name)] = ("WILAYA", w["name_fr"])

    return lookup


def _remap_entities(
    entry: dict,
    loc_lookup: dict[str, tuple[str, str]],
) -> list[dict]:
    """
    Remap ELNER-DZ LOC entities to SITE/WILAYA using the Hawas gazetteer.
    Non-LOC entities and unmatched LOCs are discarded.
    Verifies that the span text actually matches the expected surface form
    to filter out garbage from bad ELNER-DZ offsets.
    """
    remapped: list[dict] = []
    text = entry.get("text", "")
    text_len = len(text)
    for ent in entry.get("entities", []):
        if ent.get("label") != "LOC":
            continue
        start, end = ent.get("start", 0), ent.get("end", 0)
        if start < 0 or end > text_len or start >= end:
            continue

        surface = ent.get("entity", "")
        if not surface:
            surface = text[start:end]
        surface_norm = _norm(surface)
        match = loc_lookup.get(surface_norm)
        if not match:
            continue

        label, canonical = match
        span_word = text[start:end]
        span_norm = _norm(span_word)

        if surface_norm not in span_norm and span_norm not in surface_norm:
            nearby_start = max(0, start - 5)
            nearby_end = min(text_len, end + 5)
            relocated = text.find(surface, nearby_start, nearby_end)
            if relocated >= 0:
                start = relocated
                end = relocated + len(surface)
                span_word = text[start:end]
            else:
                continue

        remapped.append({
            "start": start,
            "end": end,
            "label": label,
            "word": span_word,
        })
    return remapped


def _build_tourism_regex(tourism_kws: set[str]) -> re.Pattern:
    """Compile a single regex that matches any tourism keyword (fast batch filter)."""
    escaped = sorted((re.escape(kw) for kw in tourism_kws if len(kw) >= 3),
                     key=lambda x: -len(x))
    return re.compile("|".join(escaped))


def _iter_elnerdz_entries():
    """Stream ELNER-DZ entries without loading the entire file into memory."""
    try:
        import ijson
        safe_print("  Streaming ELNER-DZ with ijson (memory-efficient) ...")
        with open(ELNERDZ_PATH, "rb") as f:
            yield from ijson.items(f, "item")
        return
    except ImportError:
        pass

    safe_print("  Loading ELNER-DZ JSON into memory (install ijson for faster streaming) ...")
    with open(ELNERDZ_PATH, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
    safe_print(f"  Loaded {len(raw_data):,} entries")
    yield from raw_data


def load_elnerdz_corpus(
    catalog, wilayas, lexicon,
    max_examples: int = 5000,
) -> list[dict]:
    """
    Load ELNER-DZ, filter for tourism, remap LOC -> SITE/WILAYA,
    re-annotate with Hawas annotation engine, and return examples.
    """
    if not ELNERDZ_PATH.exists():
        safe_print(f"  ELNER-DZ not found at {ELNERDZ_PATH}")
        return []

    tourism_kws = _build_tourism_keywords(catalog, wilayas, lexicon)
    tourism_re = _build_tourism_regex(tourism_kws)
    loc_lookup = _build_loc_lookup(catalog, wilayas)
    patterns = build_entity_patterns(catalog, wilayas, lexicon)

    candidates: list[dict] = []
    scanned = 0
    filtered = 0
    collect_target = max_examples * 3

    t0 = time.perf_counter()

    for entry in _iter_elnerdz_entries():
        scanned += 1
        if scanned % 500_000 == 0:
            elapsed = time.perf_counter() - t0
            safe_print(
                f"    ... {scanned:,} scanned, {filtered} tourism hits, "
                f"{len(candidates)} candidates ({elapsed:.0f}s)"
            )

        text = entry.get("text", "")
        if not text or len(text) < 15 or len(text) > 500:
            continue

        text_norm = _norm(text)
        if not tourism_re.search(text_norm):
            continue

        filtered += 1

        remapped = _remap_entities(entry, loc_lookup)

        all_ents = list(remapped)
        occupied: set[int] = set()
        for e in all_ents:
            occupied.update(range(e["start"], e["end"]))
        for ae in auto_annotate(text, patterns):
            span_range = set(range(ae["start"], ae["end"]))
            if not span_range & occupied:
                all_ents.append(ae)
                occupied.update(span_range)

        all_ents = prune_scraped_type_attr(all_ents, text)
        all_ents.sort(key=lambda e: e["start"])

        if not quality_filter(all_ents, len(text), relaxed=True):
            continue

        ent_labels = {e["label"] for e in all_ents}
        has_site = "SITE" in ent_labels
        has_multi = len(all_ents) >= 2
        has_rich = bool(ent_labels & {"TYPE", "PERIOD", "ATTR"})
        if not (has_site or has_multi or has_rich):
            continue

        lang = detect_lang(text)
        candidates.append({
            "id": make_id(text, "eldz"),
            "text": text,
            "entities": all_ents,
            "lang": lang,
            "source": "elnerdz",
        })

        if len(candidates) >= collect_target:
            safe_print(f"  Reached {collect_target} candidates, stopping early")
            break

    elapsed = time.perf_counter() - t0
    safe_print(
        f"  Scanned {scanned:,} ELNER-DZ entries in {elapsed:.1f}s, "
        f"{filtered} tourism matches, {len(candidates)} passed quality filter"
    )

    if len(candidates) > max_examples:
        candidates = random.sample(candidates, max_examples)
        safe_print(f"  Downsampled to {max_examples} examples")

    return candidates
