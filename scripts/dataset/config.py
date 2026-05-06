"""
Paths, constants, reference-data loading, and shared helpers.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data"
CORPUS = DATA / "corpus"
CACHE_DIR = DATA / ".scrape_cache"

ENTITY_KEY_MAP = {
    "SITE": "SITE", "SITE1": "SITE", "SITE2": "SITE",
    "WILAYA": "WILAYA", "WILAYA1": "WILAYA", "WILAYA2": "WILAYA",
    "TYPE": "TYPE",
    "PERIOD": "PERIOD",
    "ATTR": "ATTR", "ATTR2": "ATTR",
}

SYNTHETIC_LIKE_SOURCES = frozenset({
    "synthetic", "augmented", "synthetic_multi", "catalog_desc", "negative",
})

# Rows in dev/test that may be swapped out to make room for real examples (never negative).
EVAL_SWAP_SOURCES = frozenset({
    "synthetic", "augmented", "synthetic_multi", "catalog_desc",
})

SCRAPED_SOURCES = frozenset({
    "wikipedia", "wikivoyage", "youtube", "instagram", "elnerdz",
})

ARABIC_RE = re.compile(r"[\u0600-\u06FF]")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_all():
    catalog = load_json(DATA / "tourism_catalog.json")
    wilayas = load_json(DATA / "wilayas.json")
    lexicon = load_json(DATA / "tourism_lexicon.json")

    wilaya_map = {w["code"]: w for w in wilayas}
    type_map = {t["id"]: t for t in lexicon["site_types"]}
    period_map = {p["id"]: p for p in lexicon["periods"]}

    return catalog, wilayas, lexicon, wilaya_map, type_map, period_map


def safe_print(*args, **kwargs):
    try:
        print(*args, **kwargs)
    except UnicodeEncodeError:
        text = " ".join(str(a) for a in args)
        print(text.encode("utf-8", errors="replace").decode("ascii", errors="replace"),
              **kwargs)
