import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.ner.gazetteers import get_catalog, get_wilayas
from app.schemas import ExtractionResult, SiteRecord

DATA_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "sites.json"


def _load_all() -> list[dict]:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not DATA_PATH.exists():
        DATA_PATH.write_text("[]", encoding="utf-8")
    raw = DATA_PATH.read_text(encoding="utf-8")
    return json.loads(raw or "[]")


def _save_all(rows: list[dict]) -> None:
    DATA_PATH.write_text(
        json.dumps(rows, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _resolve_catalog_site_id(name: str | None) -> str | None:
    if not name:
        return None
    key = name.strip().lower()
    for site in get_catalog():
        if site["name_fr"].lower() == key:
            return site["id"]
        if site.get("name_ar") == name:
            return site["id"]
        for a in site.get("aliases") or []:
            if isinstance(a, str) and a.lower() == key:
                return site["id"]
    return None


def _extract_metadata(extraction: ExtractionResult) -> dict:
    """Pull site name, wilaya, type, period, coordinates, and catalog id from entities."""
    name = None
    wilaya = None
    site_type = None
    period = None
    lat = None
    lon = None

    for ent in extraction.entities:
        if ent.label == "SITE" and not name:
            name = ent.normalized or ent.word
        elif ent.label == "WILAYA" and not wilaya:
            wilaya = ent.normalized or ent.word
        elif ent.label == "TYPE" and not site_type:
            site_type = ent.normalized or ent.word
        elif ent.label == "PERIOD" and not period:
            period = ent.normalized or ent.word

    catalog_site_id = _resolve_catalog_site_id(name)

    if name:
        for site in get_catalog():
            if site["name_fr"].lower() == name.lower() or site.get("name_ar") == name:
                lat = site["lat"]
                lon = site["lon"]
                if not wilaya:
                    w = next(
                        (w for w in get_wilayas() if w["code"] == site["wilaya_code"]),
                        None,
                    )
                    if w:
                        wilaya = w["name_fr"]
                break

    return {
        "name": name,
        "wilaya": wilaya,
        "site_type": site_type,
        "period": period,
        "lat": lat,
        "lon": lon,
        "catalog_site_id": catalog_site_id,
    }


def list_sites() -> list[SiteRecord]:
    return [SiteRecord.model_validate(r) for r in _load_all()]


def add_site(text_source: str, extraction: ExtractionResult) -> SiteRecord:
    rows = _load_all()
    meta = _extract_metadata(extraction)
    rec = SiteRecord(
        id=str(uuid.uuid4()),
        text_source=text_source,
        extraction=extraction,
        created_at=datetime.now(timezone.utc).isoformat(),
        **meta,
    )
    rows.append(rec.model_dump(mode="json"))
    _save_all(rows)
    return rec


def reviews_for_catalog_site(catalog_site_id: str) -> list[dict]:
    """Saved user analyses linked to a catalog site (avis / sentiment)."""
    out: list[dict] = []
    for s in list_sites():
        if s.catalog_site_id != catalog_site_id:
            continue
        ex = s.extraction
        snippet = (s.text_source or "")[:200]
        if len(s.text_source or "") > 200:
            snippet += "…"
        out.append(
            {
                "record_id": s.id,
                "sentiment": ex.sentiment,
                "sentiment_score": ex.sentiment_score,
                "snippet": snippet,
                "created_at": s.created_at,
            }
        )
    out.sort(key=lambda r: r.get("created_at") or "", reverse=True)
    return out


def reviews_aggregate_by_catalog() -> dict[str, dict]:
    """One summary per catalog id for map popups (count, latest sentiment, snippet)."""
    by_cat: dict[str, list[dict]] = {}
    for s in list_sites():
        cid = s.catalog_site_id
        if not cid:
            continue
        by_cat.setdefault(cid, []).append(s)

    out: dict[str, dict] = {}
    for cid, rows in by_cat.items():
        rows.sort(key=lambda r: r.created_at or "", reverse=True)
        latest = rows[0]
        ex = latest.extraction
        snippet = (latest.text_source or "")[:120]
        if len(latest.text_source or "") > 120:
            snippet += "…"
        pos = sum(1 for r in rows if r.extraction.sentiment == "positif")
        out[cid] = {
            "count": len(rows),
            "latest_sentiment": ex.sentiment,
            "latest_snippet": snippet,
            "positive_ratio": round(pos / len(rows), 2) if rows else 0.0,
        }
    return out


def search_sites(
    q: str | None = None,
    wilaya: str | None = None,
    type_site: str | None = None,
    periode: str | None = None,
) -> list[SiteRecord]:
    sites = list_sites()
    out: list[SiteRecord] = []
    for s in sites:
        hay = (
            (s.text_source or "")
            + " " + (s.name or "")
            + " " + (s.wilaya or "")
            + " " + (s.site_type or "")
            + " " + (s.period or "")
        ).lower()
        if q and q.lower() not in hay:
            continue
        if wilaya and wilaya.lower() not in hay:
            continue
        if type_site and type_site.lower() not in hay:
            continue
        if periode and periode.lower() not in hay:
            continue
        out.append(s)
    return out
