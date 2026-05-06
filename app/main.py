import csv
import io
import logging
import random
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request
from starlette.templating import Jinja2Templates

from app.ner.gazetteers import (
    get_catalog,
    get_catalog_entries_for_api,
    get_lexicon,
    get_wilayas,
)
from app.ner.pipeline import (
    COMPARISON_MODEL_ENTRIES,
    compare_extractions_all_models,
    extract_entities,
    extract_with_ensemble,
    get_ner_model_profile,
    _try_load_model,
)
from app.schemas import CompareExtractionsResponse, ExtractionResult
from app.storage.sites_store import (
    add_site,
    list_sites,
    reviews_aggregate_by_catalog,
    reviews_for_catalog_site,
    search_sites,
)

logger = logging.getLogger(__name__)

BASE = Path(__file__).resolve().parent.parent


def _static_js_version() -> str:
    """Bust browser cache when any local ES module under static/js changes."""
    js_dir = BASE / "static" / "js"
    try:
        files = list(js_dir.glob("*.js"))
        if not files:
            return "1"
        return str(int(max(f.stat().st_mtime for f in files)))
    except OSError:
        return "1"


@asynccontextmanager
async def lifespan(application: FastAPI):
    t0 = time.perf_counter()
    logger.info("Hawas startup — preloading NER model …")
    _try_load_model()
    logger.info("Model preloaded in %.1fs", time.perf_counter() - t0)
    yield


app = FastAPI(
    title="Hawas",
    description="Système intelligent d'extraction d'entités nommées pour le patrimoine touristique algérien",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")


MAX_TEXT_BYTES = 50 * 1024  # 50 KB
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB
RATE_LIMIT_WINDOW = 60  # seconds
RATE_LIMIT_MAX = 60  # requests per window per IP

_rate_buckets: dict[str, list[float]] = {}


@app.middleware("http")
async def _rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        bucket = _rate_buckets.setdefault(client_ip, [])
        bucket[:] = [t for t in bucket if now - t < RATE_LIMIT_WINDOW]
        if len(bucket) >= RATE_LIMIT_MAX:
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=429,
                content={"detail": "Trop de requêtes — réessayez dans quelques secondes."},
            )
        bucket.append(now)
    return await call_next(request)


@app.middleware("http")
async def _cache_headers_static(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/static/") and path.endswith((".js", ".css", ".mjs")):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response


def _read_pdf(raw: bytes) -> str:
    try:
        from pypdf import PdfReader
        import io
        reader = PdfReader(io.BytesIO(raw))
        pages = [p.extract_text() or "" for p in reader.pages]
        return "\n".join(pages).strip()
    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="pypdf non installé — pip install pypdf",
        )


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def page_accueil(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {"static_v": _static_js_version()},
    )


# ── NER Extraction ──────────────────────────────────────────────

@app.get("/api/ner/model-info")
def api_ner_model_info() -> dict:
    """Métadonnées et analyse du pipeline NER (sans carte)."""
    return get_ner_model_profile()


@app.get("/api/extract/compare/models")
def api_extract_compare_models_list() -> list[dict]:
    """Ids/noms des modèles utilisés pour la comparaison multi-modèles."""
    return [{"id": mid, "name": mname} for mid, mname, _ in COMPARISON_MODEL_ENTRIES]


@app.post("/api/extract/compare", response_model=CompareExtractionsResponse)
def api_extract_compare(payload: dict) -> CompareExtractionsResponse:
    text = (payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Champ 'text' requis")
    if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Texte trop long (max {MAX_TEXT_BYTES // 1024} Ko).",
        )
    return compare_extractions_all_models(text)


@app.post("/api/extract", response_model=ExtractionResult)
def api_extract(payload: dict) -> ExtractionResult:
    text = (payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Champ 'text' requis")
    if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Texte trop long (max {MAX_TEXT_BYTES // 1024} Ko).",
        )
    diag = bool(payload.get("diagnostics"))
    use_ensemble = payload.get("ensemble")
    if use_ensemble is None:
        use_ensemble = payload.get("use_ensemble")
    if bool(use_ensemble):
        return extract_with_ensemble(text, diagnostics=diag)
    return extract_entities(text, diagnostics=diag)


@app.post("/api/extract/file", response_model=ExtractionResult)
async def api_extract_file(
    file: UploadFile = File(...),
    ensemble: bool = Form(True),
) -> ExtractionResult:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Fichier manquant")
    suffix = Path(file.filename).suffix.lower()
    raw = await file.read()

    if len(raw) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Fichier trop volumineux (max {MAX_FILE_BYTES // (1024 * 1024)} Mo).",
        )

    if suffix == ".pdf":
        text = _read_pdf(raw)
    elif suffix in (".txt", ".text", ""):
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="replace")
    else:
        raise HTTPException(
            status_code=400,
            detail="Formats acceptés : .txt, .pdf",
        )

    if not text.strip():
        raise HTTPException(status_code=400, detail="Fichier vide")
    text = text.strip()
    if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Contenu extrait trop long (max {MAX_TEXT_BYTES // 1024} Ko).",
        )
    if ensemble:
        return extract_with_ensemble(text, diagnostics=False)
    return extract_entities(text, diagnostics=False)


# ── Sites (knowledge base) ──────────────────────────────────────

@app.get("/api/sites")
def api_list_sites() -> list[dict]:
    return [s.model_dump(mode="json") for s in list_sites()]


@app.post("/api/sites")
def api_add_site(payload: dict) -> dict:
    text = (payload.get("text_source") or "").strip()
    ex = payload.get("extraction")
    if not text or not ex:
        raise HTTPException(
            status_code=400,
            detail="text_source et extraction requis",
        )
    extraction = ExtractionResult.model_validate(ex)
    site = add_site(text, extraction)
    return site.model_dump(mode="json")


@app.get("/api/search")
def api_search(
    q: str | None = None,
    wilaya: str | None = None,
    type_site: str | None = None,
    periode: str | None = None,
) -> list[dict]:
    return [
        s.model_dump(mode="json")
        for s in search_sites(q=q, wilaya=wilaya, type_site=type_site, periode=periode)
    ]


# ── Reference data ──────────────────────────────────────────────

@app.get("/api/wilayas")
def api_wilayas() -> list[dict]:
    return get_wilayas()


def _catalog_filtered(
    wilaya: str | None = None,
    type_site: str | None = None,
    period: str | None = None,
    unesco: bool | None = None,
    q: str | None = None,
) -> list[dict]:
    sites = get_catalog_entries_for_api()
    wilayas = {w["code"]: w for w in get_wilayas()}
    out: list[dict] = []
    for s in sites:
        if wilaya and s["wilaya_code"] != wilaya:
            w = wilayas.get(s["wilaya_code"], {})
            if wilaya.lower() not in (w.get("name_fr", "") + w.get("name_ar", "")).lower():
                continue
        if type_site and s["type"] != type_site:
            continue
        if period and s["period"] != period:
            continue
        if unesco is not None and s.get("unesco") != unesco:
            continue
        if q:
            haystack = (
                s["name_fr"] + " " + s["name_ar"] + " "
                + s.get("description_fr", "") + " " + s.get("description_ar", "")
                + " ".join(s.get("aliases", []))
            ).lower()
            if q.lower() not in haystack:
                continue
        w = wilayas.get(s["wilaya_code"], {})
        out.append({**s, "wilaya_name": w.get("name_fr", "")})
    return out


@app.get("/api/catalog")
def api_catalog(
    wilaya: str | None = None,
    type_site: str | None = None,
    period: str | None = None,
    unesco: bool | None = None,
    q: str | None = None,
) -> list[dict]:
    return _catalog_filtered(
        wilaya=wilaya,
        type_site=type_site,
        period=period,
        unesco=unesco,
        q=q,
    )


@app.get("/api/catalog/random")
def api_catalog_random(
    n: int = Query(1, ge=1, le=20),
    mode: Literal["random", "recommend"] = "random",
    wilaya: str | None = None,
    type_site: str | None = None,
    period: str | None = None,
    unesco: bool | None = None,
    q: str | None = None,
) -> list[dict]:
    pool = _catalog_filtered(
        wilaya=wilaya,
        type_site=type_site,
        period=period,
        unesco=unesco,
        q=q,
    )
    if not pool:
        return []
    if mode == "recommend":
        saved_ids = {s.catalog_site_id for s in list_sites() if s.catalog_site_id}
        not_saved = [s for s in pool if s["id"] not in saved_ids]
        pool = not_saved or pool
        unesco_only = [s for s in pool if s.get("unesco")]
        pool = unesco_only or pool
    k = min(n, len(pool))
    return random.sample(pool, k)


@app.get("/api/catalog/{site_id}")
def api_catalog_detail(site_id: str) -> dict:
    for s in get_catalog_entries_for_api():
        if s["id"] == site_id:
            w = next((w for w in get_wilayas() if w["code"] == s["wilaya_code"]), {})
            return {**s, "wilaya_name": w.get("name_fr", "")}
    raise HTTPException(status_code=404, detail="Site introuvable")


@app.get("/api/catalog/{site_id}/reviews")
def api_catalog_site_reviews(site_id: str) -> list[dict]:
    if not any(s["id"] == site_id for s in get_catalog_entries_for_api()):
        raise HTTPException(status_code=404, detail="Site introuvable")
    return reviews_for_catalog_site(site_id)


@app.get("/api/reviews/aggregate-by-catalog")
def api_reviews_aggregate() -> dict[str, dict]:
    return reviews_aggregate_by_catalog()


@app.get("/api/export/user-sites.csv")
def api_export_user_sites_csv() -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "id",
            "catalog_site_id",
            "name",
            "wilaya",
            "site_type",
            "period",
            "sentiment",
            "sentiment_score",
            "lat",
            "lon",
            "text_source",
            "created_at",
        ]
    )
    for s in list_sites():
        ex = s.extraction
        w.writerow(
            [
                s.id,
                s.catalog_site_id or "",
                s.name or "",
                s.wilaya or "",
                s.site_type or "",
                s.period or "",
                ex.sentiment,
                ex.sentiment_score,
                s.lat if s.lat is not None else "",
                s.lon if s.lon is not None else "",
                (s.text_source or "").replace("\r\n", " ").replace("\n", " "),
                s.created_at,
            ]
        )
    return Response(
        content="\ufeff" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="hawas_user_sites.csv"',
        },
    )


@app.get("/api/lexicon")
def api_lexicon() -> dict:
    return get_lexicon()


@app.get("/api/stats")
def api_stats() -> dict:
    catalog = get_catalog()
    sites = list_sites()
    wilayas_with_sites = set(s.get("wilaya_code") for s in catalog)
    types = set(s.get("type") for s in catalog)
    periods = set(s.get("period") for s in catalog)
    return {
        "catalog_count": len(catalog),
        "user_sites_count": len(sites),
        "wilayas_covered": len(wilayas_with_sites),
        "types_count": len(types),
        "periods_count": len(periods),
        "unesco_count": sum(1 for s in catalog if s.get("unesco")),
    }
