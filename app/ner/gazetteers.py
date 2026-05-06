"""
Gazetteer-based entity matching for Algerian tourism NER.

Loads wilayas, tourism sites catalog, and lexicon data, then
scans input text for known entities using normalized matching.
"""

from __future__ import annotations

import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Sequence

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

# Reload catalog from disk when tourism_catalog.json changes (avoids stale @lru_cache).
_CATALOG_MTIME: float = -1.0
_CATALOG_ROWS: list[dict] = []
_FRWIKI_BY_QID: dict[str, str] = {}
_FRWIKI_MTIME: float = -2.0
_API_ROWS_MTIME: float = -3.0
_API_ROWS: list[dict] = []


def _reload_catalog_from_disk() -> list[dict]:
    global _CATALOG_MTIME, _CATALOG_ROWS, _FRWIKI_MTIME, _API_ROWS_MTIME
    p = DATA_DIR / "tourism_catalog.json"
    if not p.exists():
        _CATALOG_MTIME = 0.0
        _CATALOG_ROWS = []
        _FRWIKI_MTIME = -2.0
        _API_ROWS_MTIME = -3.0
        return _CATALOG_ROWS
    mtime = p.stat().st_mtime
    if mtime != _CATALOG_MTIME:
        _CATALOG_ROWS = json.loads(p.read_text(encoding="utf-8"))
        _CATALOG_MTIME = mtime
        _FRWIKI_MTIME = -2.0
        _API_ROWS_MTIME = -3.0
    return _CATALOG_ROWS


def _fetch_frwiki_titles(qids: list[str]) -> dict[str, str]:
    """Resolve Wikidata Q-ids to French Wikipedia article titles."""
    out: dict[str, str] = {}
    if not qids:
        return out
    agent = "Hawas/1.0 (https://github.com/; tourism catalog sitelinks)"
    for i in range(0, len(qids), 45):
        chunk = qids[i : i + 45]
        qs = urllib.parse.urlencode(
            {
                "action": "wbgetentities",
                "ids": "|".join(chunk),
                "props": "sitelinks",
                "sitefilter": "frwiki",
                "format": "json",
            }
        )
        url = f"https://www.wikidata.org/w/api.php?{qs}"
        req = urllib.request.Request(url, headers={"User-Agent": agent})
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            break
        for qid, ent in payload.get("entities", {}).items():
            if "missing" in ent:
                continue
            fr = ent.get("sitelinks", {}).get("frwiki", {})
            title = fr.get("title")
            if title:
                out[qid] = title
    return out


def _fr_wikipedia_url(title: str) -> str:
    safe_title = title.replace(" ", "_")
    # Encode apostrophes and special chars; Wikipedia accepts percent-encoded titles.
    path = urllib.parse.quote(safe_title, safe="/():!")
    return f"https://fr.wikipedia.org/wiki/{path}"


def get_catalog_entries_for_api() -> list[dict]:
    """
    Same as catalog JSON plus:
    - wikipedia_fr_url: French Wikipedia article when a frwiki sitelink exists
    Always reflects the current file on disk (no stale process cache).
    """
    global _FRWIKI_BY_QID, _FRWIKI_MTIME, _API_ROWS, _API_ROWS_MTIME
    rows = _reload_catalog_from_disk()
    mtime = _CATALOG_MTIME
    if mtime != _FRWIKI_MTIME:
        qids = list({r["wikidata_id"] for r in rows if r.get("wikidata_id")})
        _FRWIKI_BY_QID = _fetch_frwiki_titles(qids) if qids else {}
        _FRWIKI_MTIME = mtime
        _API_ROWS_MTIME = -3.0
    if mtime == _API_ROWS_MTIME and _API_ROWS:
        return _API_ROWS
    enriched: list[dict] = []
    for r in rows:
        d = dict(r)
        wid = d.get("wikidata_id")
        t = _FRWIKI_BY_QID.get(wid) if wid else None
        d["wikipedia_fr_url"] = _fr_wikipedia_url(t) if t else None
        enriched.append(d)
    _API_ROWS = enriched
    _API_ROWS_MTIME = mtime
    return _API_ROWS


@dataclass
class GazetteerMatch:
    start: int
    end: int
    text: str
    label: str
    normalized: str | None = None
    wikidata_id: str | None = None
    lat: float | None = None
    lon: float | None = None
    meta: dict = field(default_factory=dict)


_ARABIC_DIACRITICS = re.compile(
    "[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC"
    "\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]"
)


def normalize_arabic(text: str) -> str:
    text = _ARABIC_DIACRITICS.sub("", text)
    text = text.replace("\u0622", "\u0627")  # آ → ا
    text = text.replace("\u0623", "\u0627")  # أ → ا
    text = text.replace("\u0625", "\u0627")  # إ → ا
    text = text.replace("\u0629", "\u0647")  # ة → ه
    text = text.replace("\u0649", "\u064A")  # ى → ي
    return text


def _strip_accents(text: str) -> str:
    """Remove Latin diacritics (é→e, ï→i, etc.)."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _normalize_for_match(text: str) -> str:
    t = normalize_arabic(text)
    t = _strip_accents(t)
    return t.lower().strip()


def _is_word_boundary(text: str, pos: int) -> bool:
    """Check if position is at a word boundary."""
    if pos <= 0 or pos >= len(text):
        return True
    c = text[pos - 1] if pos > 0 else " "
    d = text[pos] if pos < len(text) else " "
    c_alnum = c.isalnum() or ord(c) > 0x0600
    d_alnum = d.isalnum() or ord(d) > 0x0600
    return not (c_alnum and d_alnum)


@lru_cache(maxsize=1)
def _load_wilayas() -> list[dict]:
    p = DATA_DIR / "wilayas.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_lexicon() -> dict:
    p = DATA_DIR / "tourism_lexicon.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def get_wilayas() -> list[dict]:
    return _load_wilayas()


def get_catalog() -> list[dict]:
    """Raw catalog rows from tourism_catalog.json (reloads when file changes)."""
    return _reload_catalog_from_disk()


def get_lexicon() -> dict:
    return _load_lexicon()


def wilaya_surface_names(w: dict) -> list[str]:
    """Official FR/AR names plus optional aliases (alternate spellings)."""
    names: list[str] = [w.get("name_fr") or "", w.get("name_ar") or ""]
    for a in w.get("aliases") or []:
        if isinstance(a, str) and len(a.strip()) > 1:
            names.append(a.strip())
    return [n for n in names if n]


def _find_all_occurrences(
    text_norm: str,
    text_orig: str,
    pattern: str,
    label: str,
    *,
    normalized: str | None = None,
    wikidata_id: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    meta: dict | None = None,
) -> list[GazetteerMatch]:
    min_len = 4 if label in ("TYPE", "PERIOD", "ATTR") else 2
    if not pattern or len(pattern) < min_len:
        return []
    pat_norm = _normalize_for_match(pattern)
    if not pat_norm:
        return []
    matches: list[GazetteerMatch] = []
    start = 0
    while True:
        idx = text_norm.find(pat_norm, start)
        if idx == -1:
            break
        end = idx + len(pat_norm)
        if _is_word_boundary(text_norm, idx) and _is_word_boundary(text_norm, end):
            orig_fragment = text_orig[idx:end]
            matches.append(
                GazetteerMatch(
                    start=idx,
                    end=end,
                    text=orig_fragment,
                    label=label,
                    normalized=normalized,
                    wikidata_id=wikidata_id,
                    lat=lat,
                    lon=lon,
                    meta=meta or {},
                )
            )
        start = idx + 1
    return matches


def _match_wilayas(
    text_norm: str, text_orig: str
) -> list[GazetteerMatch]:
    results: list[GazetteerMatch] = []
    for w in get_wilayas():
        for name in wilaya_surface_names(w):
            results.extend(
                _find_all_occurrences(
                    text_norm, text_orig, name, "WILAYA",
                    normalized=w["name_fr"],
                    lat=w["lat"], lon=w["lon"],
                    meta={"wilaya_code": w["code"]},
                )
            )
    for m in re.finditer(r"(?<!\d)(0[1-9]|[1-4]\d|5[0-8])(?!\d)", text_orig):
        code = m.group()
        wilaya = next((w for w in get_wilayas() if w["code"] == code), None)
        if wilaya:
            results.append(
                GazetteerMatch(
                    start=m.start(),
                    end=m.end(),
                    text=code,
                    label="WILAYA",
                    normalized=wilaya["name_fr"],
                    lat=wilaya["lat"],
                    lon=wilaya["lon"],
                    meta={"wilaya_code": code},
                )
            )
    return results


def _match_sites(
    text_norm: str, text_orig: str
) -> list[GazetteerMatch]:
    """
    Match catalog sites. Primary FR/AR names that are exactly the same as the
    site's wilaya official names (e.g. Biskra / بسكرة) are not emitted as SITE,
    so the text matches WILAYA only — the commune/capital is not a distinct
    entity label from the wilaya in this gazetteer. Aliases (e.g. « Porte du Sahara »)
    still match as SITE.
    """
    results: list[GazetteerMatch] = []
    wilaya_by_code = {w["code"]: w for w in get_wilayas()}
    for site in get_catalog():
        wc = site.get("wilaya_code") or ""
        wrow = wilaya_by_code.get(wc)
        primary_is_wilaya_toponym = bool(
            wrow
            and site.get("name_fr") == wrow.get("name_fr")
            and site.get("name_ar") == wrow.get("name_ar")
        )
        names: list[str] = []
        if not primary_is_wilaya_toponym:
            names.extend([site["name_fr"], site["name_ar"]])
        for a in site.get("aliases") or []:
            if a:
                names.append(a)
        for name in names:
            if not name:
                continue
            results.extend(
                _find_all_occurrences(
                    text_norm, text_orig, name, "SITE",
                    normalized=site["name_fr"],
                    wikidata_id=site.get("wikidata_id"),
                    lat=site["lat"],
                    lon=site["lon"],
                    meta={
                        "site_id": site["id"],
                        "type": site.get("type"),
                        "period": site.get("period"),
                        "wilaya_code": site.get("wilaya_code"),
                    },
                )
            )
    return results


def _match_types(
    text_norm: str, text_orig: str
) -> list[GazetteerMatch]:
    results: list[GazetteerMatch] = []
    lex = get_lexicon()
    for stype in lex.get("site_types", []):
        all_kw = stype.get("keywords_fr", []) + stype.get("keywords_ar", [])
        all_kw += [stype["fr"], stype["ar"]]
        for kw in all_kw:
            results.extend(
                _find_all_occurrences(
                    text_norm, text_orig, kw, "TYPE",
                    normalized=stype["fr"],
                    meta={"type_id": stype["id"]},
                )
            )
    return results


def _match_periods(
    text_norm: str, text_orig: str
) -> list[GazetteerMatch]:
    results: list[GazetteerMatch] = []
    lex = get_lexicon()
    for period in lex.get("periods", []):
        all_kw = period.get("keywords_fr", []) + period.get("keywords_ar", [])
        all_kw += period.get("keywords_darija", [])
        all_kw += [period["fr"], period["ar"]]
        for kw in all_kw:
            results.extend(
                _find_all_occurrences(
                    text_norm, text_orig, kw, "PERIOD",
                    normalized=period["fr"],
                    meta={"period_id": period["id"]},
                )
            )
    return results


def _match_descriptors(
    text_norm: str, text_orig: str
) -> list[GazetteerMatch]:
    results: list[GazetteerMatch] = []
    lex = get_lexicon()
    descs = lex.get("descriptors", {})
    for kw in descs.get("fr", []) + descs.get("ar", []) + descs.get("darija", []):
        results.extend(
            _find_all_occurrences(text_norm, text_orig, kw, "ATTR")
        )
    return results


def resolve_overlaps(matches: Sequence[GazetteerMatch]) -> list[GazetteerMatch]:
    """Keep longest non-overlapping spans, preferring SITE > WILAYA > others."""
    label_priority = {"SITE": 0, "WILAYA": 1, "TYPE": 2, "PERIOD": 3, "ATTR": 4}
    sorted_matches = sorted(
        matches,
        key=lambda m: (
            -(m.end - m.start),
            label_priority.get(m.label, 99),
            m.start,
        ),
    )
    taken: list[GazetteerMatch] = []
    occupied: list[tuple[int, int]] = []
    for m in sorted_matches:
        overlaps = any(
            not (m.end <= s or m.start >= e) for s, e in occupied
        )
        if not overlaps:
            taken.append(m)
            occupied.append((m.start, m.end))
    taken.sort(key=lambda m: m.start)
    return taken


def match_all(text: str) -> list[GazetteerMatch]:
    if not text or not text.strip():
        return []
    text_norm = _normalize_for_match(text)
    text_orig = text
    if len(text_norm) != len(text_orig):
        text_orig = text_norm
        text_norm = text_norm

    all_matches: list[GazetteerMatch] = []
    all_matches.extend(_match_sites(text_norm, text_orig))
    all_matches.extend(_match_wilayas(text_norm, text_orig))
    all_matches.extend(_match_types(text_norm, text_orig))
    all_matches.extend(_match_periods(text_norm, text_orig))
    all_matches.extend(_match_descriptors(text_norm, text_orig))
    return resolve_overlaps(all_matches)
