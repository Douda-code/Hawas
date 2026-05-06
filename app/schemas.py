"""Schemas for NER extraction, site storage, and catalog (ELNER-DZ aligned)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ExtractedEntity(BaseModel):
    start: int
    end: int
    word: str
    label: str
    normalized: str | None = None
    wikidata_id: str | None = None
    lat: float | None = None
    lon: float | None = None
    confidence: float | None = None
    low_confidence: bool = False


class NerDiagnostics(BaseModel):
    """Optional per-run stats when diagnostics are requested."""

    transformer_loaded: bool = False
    transformer_ran: bool = False
    pipeline_mode: Literal["gazetteer", "gazetteer+transformer"] = "gazetteer"
    mean_prediction_confidence: float | None = None
    """Mean max softmax probability over subword tokens the model labeled as entity (B-/I-)."""
    entity_token_predictions: int = 0


class ExtractionResult(BaseModel):
    text: str
    entities: list[ExtractedEntity] = Field(default_factory=list)
    sentiment: Literal["positif", "négatif", "neutre", "mixte", "inconnu"] = "inconnu"
    sentiment_score: float = 0.0
    diagnostics: NerDiagnostics | None = None
    ensemble_model_id: str | None = None
    ensemble_model_name: str | None = None
    ensemble_selection_note: str | None = None
    ensemble_merge_note: str | None = None


class NamedExtractionRun(BaseModel):
    """One named model’s outcome in a multi-model comparison."""

    id: str
    name: str
    path: str
    extraction: ExtractionResult | None = None
    load_error: str | None = None


class ModelSelectionMeta(BaseModel):
    chosen_run_id: str
    chosen_run_name: str
    reason_fr: str


class CompareExtractionsResponse(BaseModel):
    text: str
    runs: list[NamedExtractionRun]
    chosen: ExtractionResult | None = None
    selection: ModelSelectionMeta | None = None


class SiteRecord(BaseModel):
    id: str
    text_source: str
    extraction: ExtractionResult
    name: str | None = None
    wilaya: str | None = None
    site_type: str | None = None
    period: str | None = None
    lat: float | None = None
    lon: float | None = None
    catalog_site_id: str | None = None
    created_at: str = ""


class CatalogSite(BaseModel):
    id: str
    name_fr: str
    name_ar: str
    aliases: list[str] = Field(default_factory=list)
    wilaya_code: str
    type: str
    period: str
    description_fr: str = ""
    description_ar: str = ""
    lat: float
    lon: float
    wikidata_id: str | None = None
    unesco: bool = False


class SearchQuery(BaseModel):
    q: str | None = None
    wilaya: str | None = None
    type_site: str | None = None
    periode: str | None = None
