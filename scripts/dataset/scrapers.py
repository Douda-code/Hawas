"""
Web scraping: cache layer, Wikipedia, Wikivoyage, Instagram, YouTube,
and language detection for scraped text.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from .config import ARABIC_RE, CACHE_DIR, safe_print
from .annotation import (
    auto_annotate, build_entity_patterns, prune_scraped_type_attr,
    quality_filter, split_sentences,
)
from .templates import make_id

# ═══════════════════════════════════════════════════════════════════════════════
# Scrape caching
# ═══════════════════════════════════════════════════════════════════════════════

def _cache_key(namespace: str, *parts: str) -> str:
    raw = f"{namespace}:{'|'.join(parts)}"
    return hashlib.md5(raw.encode()).hexdigest()


def _cache_get(namespace: str, *parts: str):
    path = CACHE_DIR / namespace / f"{_cache_key(namespace, *parts)}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def _cache_put(value, namespace: str, *parts: str):
    d = CACHE_DIR / namespace
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{_cache_key(namespace, *parts)}.json"
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


# ═══════════════════════════════════════════════════════════════════════════════
# Language detection for scraped captions / comments
# ═══════════════════════════════════════════════════════════════════════════════

_DARIJA_AR_RE = re.compile(
    r"(?:بزاف|هايل|خطير|واعر|يستاهل|لازم|واش|كاين|نروح|تزور|بلاصة|حاجة|كيفاش|وين|نتاع)",
)
_ARABIZI_RE = re.compile(
    r"\b(?:ro7|n7ab|3la|wa9t|7aja|bzaf|lazem|wach|nchalah|yesta7el|"
    r"khouya|s7abi|blasa|7ab|nzour|tzourou|wallah|9bal|3omri|fiha)\b", re.I,
)


def detect_lang(text: str) -> str:
    has_arabic = ARABIC_RE.search(text)
    has_arabizi = _ARABIZI_RE.search(text)
    if has_arabic:
        if _DARIJA_AR_RE.search(text):
            return "dz_ar"
        return "ar"
    if has_arabizi:
        return "dz_lat"
    return "fr"


# ═══════════════════════════════════════════════════════════════════════════════
# Wikipedia scraping + auto-annotation
# ═══════════════════════════════════════════════════════════════════════════════

def fetch_wikipedia(title: str, lang: str = "fr", retries: int = 2,
                    use_cache: bool = False) -> str | None:
    if use_cache:
        cached = _cache_get("wiki", lang, title)
        if cached is not None:
            return cached.get("text")
    params = {
        "action": "query", "prop": "extracts", "exintro": "1",
        "explaintext": "1", "titles": title, "format": "json", "redirects": "1",
    }
    url = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Hawas-Tourism-NER/1.0 (university project)"
            })
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode())
            pages = data.get("query", {}).get("pages", {})
            for pid, page in pages.items():
                if pid == "-1" or "missing" in page:
                    if use_cache:
                        _cache_put({"text": None}, "wiki", lang, title)
                    return None
                extract = page.get("extract", "")
                result = extract if len(extract) > 50 else None
                if use_cache:
                    _cache_put({"text": result}, "wiki", lang, title)
                return result
        except Exception:
            if attempt < retries:
                time.sleep(1.5)
    return None


def fetch_wikipedia_first(
    titles: list[str],
    lang: str = "fr",
    retries: int = 2,
    use_cache: bool = False,
) -> str | None:
    for title in titles:
        if not title or not str(title).strip():
            continue
        ext = fetch_wikipedia(title.strip(), lang, retries=retries, use_cache=use_cache)
        if ext:
            return ext
    return None


def _wilaya_fr_wikipedia_titles(name_fr: str) -> list[str]:
    n = (name_fr or "").strip()
    if not n:
        return []
    cands = [
        f"{n} (wilaya)",
        f"Wilaya d'{n}",
        f"Wilaya de {n}",
        n,
    ]
    out: list[str] = []
    seen: set[str] = set()
    for t in cands:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def _wikipedia_site_title_candidates(site: dict, lang: str) -> list[str]:
    """Prefer display name, then aliases (Latin vs Arabic script by lang)."""
    out: list[str] = []
    ar_re = ARABIC_RE
    if lang == "fr":
        if site.get("name_fr"):
            out.append(site["name_fr"])
        for a in site.get("aliases", []):
            if a and not ar_re.search(a):
                out.append(a)
    else:
        if site.get("name_ar"):
            out.append(site["name_ar"])
        for a in site.get("aliases", []):
            if a and ar_re.search(a):
                out.append(a)
        for a in site.get("aliases", []):
            if a and not ar_re.search(a) and len(a) > 2:
                out.append(a)
    seen: set[str] = set()
    uniq: list[str] = []
    for t in out:
        if t and t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


_WIKI_EXTRA_TOPIC_GROUPS: list[tuple[str, list[str]]] = [
    ("ar", ["السياحة في الجزائر"]),
    (
        "ar",
        [
            "التراث العالمي في الجزائر",
            "قائمة مواقع التراث العالمي في الجزائر",
            "مواقع التراث العالمي في الجزائر",
        ],
    ),
    (
        "ar",
        [
            "الآثار الرومانية في الجزائر",
            "أثار رومانية في الجزائر",
            "الحضارة الرومانية في الجزائر",
        ],
    ),
    (
        "ar",
        [
            "المعالم الأثرية في الجزائر",
            "الآثار في الجزائر",
            "مواقع أثرية في الجزائر",
        ],
    ),
    (
        "ar",
        [
            "قائمة المساجد التاريخية في الجزائر",
            "مساجد الجزائر",
            "المساجد في الجزائر",
        ],
    ),
    (
        "ar",
        [
            "الحظائر الوطنية في الجزائر",
            "المحميات الطبيعية في الجزائر",
            "الحدائق الوطنية في الجزائر",
        ],
    ),
    (
        "ar",
        [
            "قائمة المتاحف في الجزائر",
            "متاحف الجزائر",
            "المتاحف في الجزائر",
        ],
    ),
    ("ar", ["الصحراء الجزائرية"]),
    ("ar", ["جبال الأوراس"]),
    ("ar", ["منطقة القبائل"]),
    (
        "ar",
        [
            "الطاسيلي ناجر",
            "طاسيلي ناجر",
            "تاسيلي ناجر",
            "طاسيلي أججر",
        ],
    ),
    ("ar", ["وادي ميزاب", "مزاب", "وادي مزاب"]),
    (
        "fr",
        [
            "Tourisme en Algérie",
            "Tourisme en algérie",
        ],
    ),
    (
        "fr",
        [
            "Liste du patrimoine mondial en Algérie",
            "Patrimoine mondial en Algérie",
        ],
    ),
    (
        "fr",
        [
            "Sites et monuments d'Algérie",
            "Patrimoine culturel algérien",
            "Monuments historiques d'Algérie",
        ],
    ),
    ("fr", ["Parcs nationaux d'Algérie"]),
    ("fr", ["Sahara algérien", "Sahara (Algérie)"]),
    ("fr", ["Aurès", "Région de l'Aurès"]),
    ("fr", ["Kabylie", "La Kabylie"]),
    ("fr", ["Vallée du M'zab", "Mzab", "Ghardaïa"]),
    ("fr", ["Tassili n'Ajjer", "Tassili-n-Ajjer"]),
]


def scrape_wikipedia_corpus(catalog, wilayas, lexicon,
                            use_cache: bool = False) -> list[dict]:
    patterns = build_entity_patterns(catalog, wilayas, lexicon)
    examples: list[dict] = []
    seen: set[str] = set()

    # Phase 1: individual site pages (fr + ar)
    total = len(catalog)
    for i, site in enumerate(catalog):
        for lang, name_key in [("fr", "name_fr"), ("ar", "name_ar")]:
            titles = _wikipedia_site_title_candidates(site, lang)
            if not titles:
                continue
            safe_print(
                f"  [{i+1}/{total}] Wikipedia {lang}: {site['id']} ...",
                end=" ", flush=True,
            )
            extract = fetch_wikipedia_first(titles, lang, use_cache=use_cache)
            if not extract:
                safe_print("not found")
                continue
            sentences = split_sentences(extract)
            count = 0
            for sent in sentences[:5]:
                if sent in seen:
                    continue
                seen.add(sent)
                ents = prune_scraped_type_attr(auto_annotate(sent, patterns), sent)
                if ents and quality_filter(ents, len(sent), relaxed=True):
                    examples.append({
                        "id": make_id(sent, f"wiki_{lang}"),
                        "text": sent,
                        "entities": ents,
                        "lang": lang,
                        "source": "wikipedia",
                    })
                    count += 1
            safe_print(f"{count} sentences")
            time.sleep(0.5)

    # Phase 2: Arabic wilaya pages
    phase2: list[tuple[list[str], str]] = []
    for w in wilayas:
        if w.get("name_ar"):
            phase2.append(([f"ولاية {w['name_ar']}"], "ar"))
        if w.get("name_fr"):
            phase2.append((_wilaya_fr_wikipedia_titles(w["name_fr"]), "fr"))
    total2 = len(phase2)
    for i, (titles, lang) in enumerate(phase2):
        label = (titles[0] if titles else "")[:35]
        safe_print(
            f"  [wilaya {i+1}/{total2}] Wikipedia {lang}: {label} ...",
            end=" ", flush=True,
        )
        extract = fetch_wikipedia_first(titles, lang, use_cache=use_cache)
        if not extract:
            safe_print("not found")
            continue
        sentences = split_sentences(extract)
        count = 0
        for sent in sentences[:8]:
            if sent in seen:
                continue
            seen.add(sent)
            ents = prune_scraped_type_attr(auto_annotate(sent, patterns), sent)
            if ents and quality_filter(ents, len(sent), relaxed=True):
                examples.append({
                    "id": make_id(sent, f"wiki_{lang}"),
                    "text": sent,
                    "entities": ents,
                    "lang": lang,
                    "source": "wikipedia",
                })
                count += 1
        safe_print(f"{count} sentences")
        time.sleep(0.5)

    # Phase 3: broad topic pages
    phase3 = list(_WIKI_EXTRA_TOPIC_GROUPS)
    total3 = len(phase3)
    for i, (lang, titles) in enumerate(phase3):
        label = (titles[0] if titles else "")[:35]
        safe_print(
            f"  [topic {i+1}/{total3}] Wikipedia {lang}: {label} ...",
            end=" ", flush=True,
        )
        extract = fetch_wikipedia_first(titles, lang, use_cache=use_cache)
        if not extract:
            safe_print("not found")
            continue
        sentences = split_sentences(extract)
        count = 0
        for sent in sentences[:10]:
            if sent in seen:
                continue
            seen.add(sent)
            ents = prune_scraped_type_attr(auto_annotate(sent, patterns), sent)
            if ents and quality_filter(ents, len(sent), relaxed=True):
                examples.append({
                    "id": make_id(sent, f"wiki_{lang}"),
                    "text": sent,
                    "entities": ents,
                    "lang": lang,
                    "source": "wikipedia",
                })
                count += 1
        safe_print(f"{count} sentences")
        time.sleep(0.5)

    return examples


# ═══════════════════════════════════════════════════════════════════════════════
# Wikivoyage scraping + auto-annotation
# ═══════════════════════════════════════════════════════════════════════════════

def fetch_wikivoyage(title: str, lang: str = "fr", retries: int = 2,
                     use_cache: bool = False) -> str | None:
    """Fetch the full text extract of a Wikivoyage article."""
    if use_cache:
        cached = _cache_get("wikivoyage", lang, title)
        if cached is not None:
            return cached.get("text")
    params = {
        "action": "query", "prop": "extracts",
        "explaintext": "1", "titles": title, "format": "json", "redirects": "1",
    }
    url = f"https://{lang}.wikivoyage.org/w/api.php?" + urllib.parse.urlencode(params)
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Hawas-Tourism-NER/1.0 (university project)"
            })
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode())
            pages = data.get("query", {}).get("pages", {})
            for pid, page in pages.items():
                if pid == "-1" or "missing" in page:
                    if use_cache:
                        _cache_put({"text": None}, "wikivoyage", lang, title)
                    return None
                extract = page.get("extract", "")
                result = extract if len(extract) > 50 else None
                if use_cache:
                    _cache_put({"text": result}, "wikivoyage", lang, title)
                return result
        except Exception:
            if attempt < retries:
                time.sleep(1.5)
    return None


def fetch_wikivoyage_first(
    titles: list[str],
    lang: str = "fr",
    retries: int = 2,
    use_cache: bool = False,
) -> str | None:
    for title in titles:
        if not title or not str(title).strip():
            continue
        ext = fetch_wikivoyage(title.strip(), lang, retries=retries, use_cache=use_cache)
        if ext:
            return ext
    return None


_WIKIVOYAGE_FR_TITLE_ALTS: dict[str, list[str]] = {
    "Tipaza": ["Tipasa"],
    "Tébessa": ["Tebessa"],
    "M'Sila": ["M'Sila (Algérie)", "Msila"],
    "Illizi": ["Illizi (Algérie)"],
}


def _wikivoyage_title_candidates(name_fr: str) -> list[str]:
    n = (name_fr or "").strip()
    if not n:
        return []
    cands = [
        n,
        f"{n} (Algérie)",
        f"{n}, Algérie",
    ]
    cands.extend(_WIKIVOYAGE_FR_TITLE_ALTS.get(n, []))
    out: list[str] = []
    seen: set[str] = set()
    for t in cands:
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def scrape_wikivoyage_corpus(
    catalog,
    wilayas,
    lexicon,
    use_cache: bool = False,
    include_ar: bool = False,
) -> list[dict]:
    patterns = build_entity_patterns(catalog, wilayas, lexicon)
    examples: list[dict] = []
    seen: set[str] = set()

    search_terms: list[tuple[str, list[str]]] = [("fr", ["Algérie"])]
    if include_ar:
        search_terms.append(("ar", ["الجزائر", "Algérie"]))
    for w in wilayas:
        if w.get("name_fr"):
            search_terms.append(("fr", _wikivoyage_title_candidates(w["name_fr"])))
        if include_ar and w.get("name_ar"):
            na = w["name_ar"].strip()
            ar_cands = [na, f"{na} (الجزائر)", f"ولاية {na}"]
            search_terms.append(("ar", list(dict.fromkeys(ar_cands))))

    total = len(search_terms)
    for i, (lang, titles) in enumerate(search_terms):
        label = (titles[0] if titles else "")[:40]
        safe_print(
            f"  [{i+1}/{total}] Wikivoyage {lang}: {label} ...",
            end=" ", flush=True,
        )
        extract = fetch_wikivoyage_first(titles, lang, use_cache=use_cache)
        if not extract:
            safe_print("not found")
            continue
        sentences = split_sentences(extract)
        count = 0
        for sent in sentences[:8]:
            if sent in seen:
                continue
            seen.add(sent)
            ents = prune_scraped_type_attr(auto_annotate(sent, patterns), sent)
            if ents and quality_filter(ents, len(sent), relaxed=True):
                examples.append({
                    "id": make_id(sent, f"wv_{lang}"),
                    "text": sent,
                    "entities": ents,
                    "lang": lang,
                    "source": "wikivoyage",
                })
                count += 1
        safe_print(f"{count} sentences")
        time.sleep(0.5)

    return examples


# ═══════════════════════════════════════════════════════════════════════════════
# Instagram scraping + auto-annotation
# ═══════════════════════════════════════════════════════════════════════════════

_INSTAGRAM_ACCOUNTS = [
    "visitalgeria", "discoveralgeria", "algeria.tourism",
    "algeriantourism_", "algerie_tourisme", "algerie_nature",
    "dz_tourism", "tourisme_algerie", "saharaalgeria",
    "visit.constantine", "visit_oran",
]


def scrape_instagram_corpus(catalog, wilayas, lexicon,
                            max_posts_per_account: int = 30) -> list[dict]:
    try:
        import instaloader
    except ImportError:
        safe_print("  instaloader not installed — pip install instaloader")
        return []

    patterns = build_entity_patterns(catalog, wilayas, lexicon)
    examples: list[dict] = []
    seen: set[str] = set()

    L = instaloader.Instaloader(
        download_pictures=False, download_videos=False,
        download_video_thumbnails=False, download_geotags=False,
        download_comments=False, save_metadata=False,
        compress_json=False, quiet=True,
    )

    for account in _INSTAGRAM_ACCOUNTS:
        safe_print(f"  @{account} ...", end=" ", flush=True)
        try:
            profile = instaloader.Profile.from_username(L.context, account)
        except Exception:
            safe_print("not found / private")
            continue

        count = 0
        fetched = 0
        try:
            for post in profile.get_posts():
                if fetched >= max_posts_per_account:
                    break
                fetched += 1
                caption = post.caption or ""
                if len(caption) < 20:
                    continue
                for sent in split_sentences(caption):
                    if sent in seen or len(sent) < 25:
                        continue
                    seen.add(sent)
                    ents = prune_scraped_type_attr(auto_annotate(sent, patterns), sent)
                    if ents and quality_filter(ents, len(sent), relaxed=True):
                        lang = detect_lang(sent)
                        examples.append({
                            "id": make_id(sent, "ig"),
                            "text": sent,
                            "entities": ents,
                            "lang": lang,
                            "source": "instagram",
                        })
                        count += 1
        except Exception as exc:
            safe_print(f"error ({type(exc).__name__})", end=" ")

        safe_print(f"{fetched} posts, {count} annotated")
        time.sleep(2)

    return examples


# ═══════════════════════════════════════════════════════════════════════════════
# YouTube scraping + auto-annotation (via Data API v3)
# ═══════════════════════════════════════════════════════════════════════════════

_YT_SEARCH_QUERIES = [
    "tourisme Algérie", "sites touristiques Algérie", "voyage Algérie",
    "patrimoine algérien", "Sahara algérien voyage", "plages Algérie",
    "ruines romaines Algérie", "Casbah Alger", "Tassili n'Ajjer",
    "Djémila Algérie", "Timgad Algérie", "Ghardaia M'zab",
    "Tipaza Algérie", "Constantine Algérie tourisme",
    "السياحة في الجزائر", "أجمل مناطق الجزائر", "تراث الجزائر",
    "Algérie vlog tourisme", "الصحراء الجزائرية",
    "Algérie patrimoine UNESCO",
]


def _yt_api_get(endpoint: str, params: dict, api_key: str,
                retries: int = 2) -> dict | None:
    params["key"] = api_key
    url = f"https://www.googleapis.com/youtube/v3/{endpoint}?" + urllib.parse.urlencode(params)
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Hawas-Tourism-NER/1.0 (university project)"
            })
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 403:
                safe_print("  [YouTube] quota exceeded or forbidden")
                return None
            if attempt < retries:
                time.sleep(2)
        except Exception:
            if attempt < retries:
                time.sleep(2)
    return None


def _yt_search(query: str, api_key: str, max_results: int = 20,
               use_cache: bool = False) -> list[dict]:
    if use_cache:
        cached = _cache_get("youtube_search", query)
        if cached is not None:
            return cached

    data = _yt_api_get("search", {
        "part": "snippet", "q": query, "type": "video",
        "maxResults": str(max_results), "relevanceLanguage": "fr",
    }, api_key)
    items = data.get("items", []) if data else []
    if use_cache:
        _cache_put(items, "youtube_search", query)
    return items


def _yt_comments(video_id: str, api_key: str, max_results: int = 30,
                 use_cache: bool = False) -> list[str]:
    if use_cache:
        cached = _cache_get("youtube_comments", video_id)
        if cached is not None:
            return cached

    data = _yt_api_get("commentThreads", {
        "part": "snippet", "videoId": video_id,
        "maxResults": str(max_results), "order": "relevance",
        "textFormat": "plainText",
    }, api_key)
    bodies: list[str] = []
    if data:
        for item in data.get("items", []):
            text = (item.get("snippet", {})
                        .get("topLevelComment", {})
                        .get("snippet", {})
                        .get("textDisplay", ""))
            if text and len(text) > 20:
                bodies.append(text)

    if use_cache:
        _cache_put(bodies, "youtube_comments", video_id)
    return bodies


def scrape_youtube_corpus(catalog, wilayas, lexicon,
                          api_key: str, use_cache: bool = False) -> list[dict]:
    patterns = build_entity_patterns(catalog, wilayas, lexicon)
    examples: list[dict] = []
    seen: set[str] = set()
    seen_videos: set[str] = set()

    total = len(_YT_SEARCH_QUERIES)
    for i, query in enumerate(_YT_SEARCH_QUERIES):
        safe_print(f"  [{i+1}/{total}] YouTube: {query[:40]} ...", end=" ", flush=True)
        items = _yt_search(query, api_key, use_cache=use_cache)
        if not items:
            safe_print("0 results")
            time.sleep(0.5)
            continue

        count = 0
        for item in items:
            video_id = item.get("id", {}).get("videoId", "")
            if not video_id or video_id in seen_videos:
                continue
            seen_videos.add(video_id)

            snippet = item.get("snippet", {})
            texts: list[str] = []

            title = snippet.get("title", "")
            if title and len(title) > 15:
                texts.append(title)
            desc = snippet.get("description", "")
            if desc and len(desc) > 30:
                texts.append(desc)

            comments = _yt_comments(video_id, api_key, use_cache=use_cache)
            texts.extend(comments)
            time.sleep(0.3)

            for raw_text in texts:
                for sent in split_sentences(raw_text):
                    if sent in seen or len(sent) < 25:
                        continue
                    seen.add(sent)
                    ents = prune_scraped_type_attr(auto_annotate(sent, patterns), sent)
                    if ents and quality_filter(ents, len(sent), relaxed=True):
                        lang = detect_lang(sent)
                        examples.append({
                            "id": make_id(sent, "yt"),
                            "text": sent,
                            "entities": ents,
                            "lang": lang,
                            "source": "youtube",
                        })
                        count += 1

        safe_print(f"{len(items)} videos, {count} annotated")
        time.sleep(1)

    return examples
