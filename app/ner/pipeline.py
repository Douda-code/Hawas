"""
NER pipeline for Algerian tourism text.

Strategy:
  1. Gazetteer matching (wilayas, sites, types, periods, descriptors)
  2. Optional transformer model (if available under models/ner_tourism/, including Kaggle export under …/kaggle/working/ner_tourism/)
  3. Semantic fallback — validate low-confidence ATTR/PERIOD via embeddings
  4. Darija / arabizi sentiment lexicon (SENTIMENT spans)
  5. Sentiment analysis
"""

from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path

from app.ner.gazetteers import (
    GazetteerMatch,
    match_all,
    normalize_arabic,
    wilaya_surface_names,
)
from app.ner.semantic_fallback import is_semantically_valid
from app.ner.sentiment import analyze_sentiment
from app.ner.sentiment_lexicon import append_sentiment_lexicon_entities
from app.ner.text_cleaning import clean_text
from app.schemas import (
    CompareExtractionsResponse,
    ExtractionResult,
    ExtractedEntity,
    ModelSelectionMeta,
    NamedExtractionRun,
    NerDiagnostics,
)

logger = logging.getLogger(__name__)

_MODEL = None
_TOKENIZER = None
_MODEL_LOADED = False
_MODEL_IS_ONNX = False
_ID2LABEL: dict[int, str] = {}

_MODELS_ROOT = Path(__file__).resolve().parent.parent.parent / "models"
_NER_TOURISM_LEGACY = _MODELS_ROOT / "ner_tourism"
_NER_TOURISM_KAGGLE_BUNDLE = _NER_TOURISM_LEGACY / "kaggle" / "working" / "ner_tourism"


def _has_loadable_hf_weights(model_dir: Path) -> bool:
    """True if directory looks like a Hugging Face token-classification export we can load."""
    if not model_dir.is_dir():
        return False
    onnx_dir = model_dir / "onnx"
    if onnx_dir.is_dir() and any(onnx_dir.glob("*.onnx")):
        return True
    if not (model_dir / "config.json").is_file():
        return False
    return bool(any(model_dir.glob("*.safetensors")) or any(model_dir.glob("pytorch_model.bin")))


def _resolve_default_ner_model_dir() -> Path:
    """Prefer Kaggle-style subtree when present; else flat models/ner_tourism/."""
    if _has_loadable_hf_weights(_NER_TOURISM_KAGGLE_BUNDLE):
        return _NER_TOURISM_KAGGLE_BUNDLE
    return _NER_TOURISM_LEGACY


MODELS_DIR = _resolve_default_ner_model_dir()
ONNX_DIR = MODELS_DIR / "onnx"

# Named checkpoint folders under models/ — used only by /api/extract/compare (display names for UI).
COMPARISON_MODEL_ENTRIES: list[tuple[str, str, Path]] = [
    ("adel", "Adel", _MODELS_ROOT / "adel_model"),
    ("imed", "Imed", _MODELS_ROOT / "imed_model"),
    ("rami", "Rami", _MODELS_ROOT / "rami_model"),
    ("fares", "Fares", _MODELS_ROOT / "fares_model"),
    ("ner_tourism", "NER Tourism", MODELS_DIR),
]

_BUNDLE_CACHE: dict[str, tuple[object, object, dict[int, str], bool] | None] = {}


def _hf_auto_token_classification_and_tokenizer():
    """Resolve HF auto classes even when top-level `transformers` exports are broken."""
    try:
        from transformers import AutoModelForTokenClassification, AutoTokenizer
    except ImportError:  # pragma: no cover
        from transformers.models.auto.modeling_auto import AutoModelForTokenClassification
        from transformers.models.auto.tokenization_auto import AutoTokenizer
    return AutoModelForTokenClassification, AutoTokenizer


def _from_pretrained_pt_token_classifier(
    model_dir: str, *, trust_remote_code: bool,
) -> tuple[object, object]:
    """Load PyTorch token classifier with materialized weights (avoids meta tensors)."""
    AutoModelForTokenClassification, AutoTokenizer = _hf_auto_token_classification_and_tokenizer()
    tokenizer = AutoTokenizer.from_pretrained(model_dir, trust_remote_code=trust_remote_code)
    try:
        model = AutoModelForTokenClassification.from_pretrained(
            model_dir,
            trust_remote_code=trust_remote_code,
            low_cpu_mem_usage=False,
            device_map=None,
        )
    except TypeError:
        model = AutoModelForTokenClassification.from_pretrained(
            model_dir,
            trust_remote_code=trust_remote_code,
        )
    model.eval()
    try:
        model.to("cpu")
    except (AttributeError, RuntimeError):
        pass
    try:
        p = next(model.parameters())
        if getattr(p, "is_meta", False):
            raise RuntimeError("Model parameters are on meta device — weights not loaded")
    except StopIteration:
        pass
    return model, tokenizer


def _try_load_model() -> bool:
    """Load the NER model, preferring ONNX runtime when available."""
    global _MODEL, _TOKENIZER, _MODEL_LOADED, _MODEL_IS_ONNX, _ID2LABEL
    if _MODEL_LOADED:
        return _MODEL is not None
    _MODEL_LOADED = True

    onnx_available = ONNX_DIR.exists() and any(ONNX_DIR.glob("*.onnx"))
    if onnx_available:
        try:
            from optimum.onnxruntime import ORTModelForTokenClassification
            _, AutoTokenizer = _hf_auto_token_classification_and_tokenizer()
            _TOKENIZER = AutoTokenizer.from_pretrained(str(ONNX_DIR))
            _MODEL = ORTModelForTokenClassification.from_pretrained(str(ONNX_DIR))
            _ID2LABEL = _normalize_id2label(_MODEL.config.id2label)
            _MODEL_IS_ONNX = True
            logger.info("Loaded ONNX model from %s", ONNX_DIR)
            return True
        except Exception:
            logger.warning("ONNX load failed, falling back to PyTorch", exc_info=True)

    if not MODELS_DIR.exists():
        logger.info("No fine-tuned model at %s — using gazetteer only", MODELS_DIR)
        return False
    try:
        _MODEL, _TOKENIZER = _from_pretrained_pt_token_classifier(
            str(MODELS_DIR), trust_remote_code=False,
        )
        _ID2LABEL = _normalize_id2label(_MODEL.config.id2label)
        _MODEL_IS_ONNX = False
        logger.info("Loaded fine-tuned PyTorch model from %s", MODELS_DIR)
        return True
    except Exception:
        logger.warning("Failed to load transformer model", exc_info=True)
        return False


def _normalize_id2label(raw: dict | None) -> dict[int, str]:
    if not raw:
        return {}
    out: dict[int, str] = {}
    for k, v in raw.items():
        if isinstance(k, int):
            ik = k
        elif isinstance(k, str) and k.isdigit():
            ik = int(k)
        else:
            try:
                ik = int(k)  # type: ignore[arg-type]
            except (TypeError, ValueError):
                continue
        out[ik] = str(v)
    return out


def _load_transformer_bundle(model_dir: Path) -> tuple[object, object, dict[int, str], bool] | None:
    """Load tokenizer + token-classification model from a directory (ONNX subfolder if present)."""
    model_dir = model_dir.resolve()
    onnx_dir = model_dir / "onnx"
    if onnx_dir.exists() and any(onnx_dir.glob("*.onnx")):
        try:
            from optimum.onnxruntime import ORTModelForTokenClassification
            _, AutoTokenizer = _hf_auto_token_classification_and_tokenizer()

            tok = AutoTokenizer.from_pretrained(str(onnx_dir), trust_remote_code=True)
            model = ORTModelForTokenClassification.from_pretrained(str(onnx_dir))
            idl = _normalize_id2label(model.config.id2label)
            return model, tok, idl, True
        except Exception:
            logger.warning("ONNX load failed for %s", model_dir, exc_info=True)

    if not model_dir.exists():
        logger.info("Model directory missing: %s", model_dir)
        return None
    try:
        model, tok = _from_pretrained_pt_token_classifier(
            str(model_dir), trust_remote_code=True,
        )
        idl = _normalize_id2label(model.config.id2label)
        return model, tok, idl, False
    except Exception:
        logger.warning("Failed to load PyTorch model from %s", model_dir, exc_info=True)
        return None


def _get_cached_bundle(model_dir: Path) -> tuple[object, object, dict[int, str], bool] | None:
    key = str(model_dir.resolve())
    if key not in _BUNDLE_CACHE:
        _BUNDLE_CACHE[key] = _load_transformer_bundle(model_dir)
    return _BUNDLE_CACHE[key]


_CONFIDENCE_THRESHOLD = 0.6


def _run_transformer_on_window(
    text: str,
    token_ids,
    attention_mask,
    offsets: list[tuple[int, int]],
    max_probs: list[float],
    preds: list[int],
    id2label: dict[int, str],
    *,
    collect_diagnostics: bool = False,
) -> tuple[list[ExtractedEntity], list[float]]:
    """Decode BIO predictions for a single window into entities with confidence."""
    entities: list[ExtractedEntity] = []
    current: dict | None = None
    current_probs: list[float] = []
    diag_confidences: list[float] = []

    for idx, (pred_id, (start, end)) in enumerate(zip(preds, offsets)):
        if start == 0 and end == 0:
            if current:
                conf = sum(current_probs) / len(current_probs) if current_probs else 0.0
                current["confidence"] = round(conf, 4)
                current["low_confidence"] = conf < _CONFIDENCE_THRESHOLD
                entities.append(ExtractedEntity(**current))
                current = None
                current_probs = []
            continue
        label = id2label.get(pred_id, "O")
        if collect_diagnostics and label != "O":
            diag_confidences.append(float(max_probs[idx]))
        if label.startswith("B-"):
            if current:
                conf = sum(current_probs) / len(current_probs) if current_probs else 0.0
                current["confidence"] = round(conf, 4)
                current["low_confidence"] = conf < _CONFIDENCE_THRESHOLD
                entities.append(ExtractedEntity(**current))
            tag = label[2:]
            current = {
                "start": start, "end": end,
                "word": text[start:end], "label": tag,
            }
            current_probs = [float(max_probs[idx])]
        elif label.startswith("I-"):
            tag = label[2:]
            if current and tag == current["label"]:
                current["end"] = end
                current["word"] = text[current["start"]:end]
                current_probs.append(float(max_probs[idx]))
            else:
                if current:
                    conf = sum(current_probs) / len(current_probs) if current_probs else 0.0
                    current["confidence"] = round(conf, 4)
                    current["low_confidence"] = conf < _CONFIDENCE_THRESHOLD
                    entities.append(ExtractedEntity(**current))
                current = {
                    "start": start, "end": end,
                    "word": text[start:end], "label": tag,
                }
                current_probs = [float(max_probs[idx])]
        else:
            if current:
                conf = sum(current_probs) / len(current_probs) if current_probs else 0.0
                current["confidence"] = round(conf, 4)
                current["low_confidence"] = conf < _CONFIDENCE_THRESHOLD
                entities.append(ExtractedEntity(**current))
                current = None
                current_probs = []
    if current:
        conf = sum(current_probs) / len(current_probs) if current_probs else 0.0
        current["confidence"] = round(conf, 4)
        current["low_confidence"] = conf < _CONFIDENCE_THRESHOLD
        entities.append(ExtractedEntity(**current))

    return entities, diag_confidences


def _merge_window_entities(
    all_entities: list[list[ExtractedEntity]],
) -> list[ExtractedEntity]:
    """Merge entities from overlapping windows, keeping higher-confidence spans."""
    merged: list[ExtractedEntity] = []
    used_ranges: list[tuple[int, int, float]] = []
    flat = [ent for window in all_entities for ent in window]
    flat.sort(key=lambda e: (-(e.confidence or 0.0), e.start))
    for ent in flat:
        overlaps = False
        for s, e, _ in used_ranges:
            if not (ent.end <= s or ent.start >= e):
                overlaps = True
                break
        if not overlaps:
            merged.append(ent)
            used_ranges.append((ent.start, ent.end, ent.confidence or 0.0))
    merged.sort(key=lambda e: e.start)
    return merged


def _run_transformer(
    text: str,
    *,
    collect_diagnostics: bool = False,
    model=None,
    tokenizer=None,
    id2label: dict[int, str] | None = None,
) -> tuple[list[ExtractedEntity], dict | None]:
    """Run token classification with sliding-window chunking for long text.

    Splits text into overlapping 512-token windows and merges entity spans
    across windows. Each entity carries a per-span confidence score (mean
    softmax probability of its subword tokens).

    Applies ``clean_text`` so tokenizer input matches training / ``extract_entities``,
    even if this helper is invoked directly.
    """
    text = clean_text(text or "")
    if not text.strip():
        return [], None

    m = model if model is not None else _MODEL
    tok = tokenizer if tokenizer is not None else _TOKENIZER
    idl = id2label if id2label is not None else _ID2LABEL
    if m is None or tok is None:
        return [], None
    try:
        import torch

        stride = 64
        max_len = 512
        full_enc = tok(
            text, return_offsets_mapping=True,
            add_special_tokens=False,
        )
        full_ids = full_enc["input_ids"]
        full_offsets = full_enc["offset_mapping"]
        total_tokens = len(full_ids)

        if total_tokens <= max_len - 2:
            windows = [(0, total_tokens)]
        else:
            windows = []
            start = 0
            while start < total_tokens:
                end = min(start + max_len - 2, total_tokens)
                windows.append((start, end))
                if end >= total_tokens:
                    break
                start = end - stride

        all_window_entities: list[list[ExtractedEntity]] = []
        all_diag: list[float] = []

        for win_start, win_end in windows:
            win_ids = full_ids[win_start:win_end]
            cls_id = tok.cls_token_id or 0
            sep_id = tok.sep_token_id or 0
            input_ids = [cls_id] + win_ids + [sep_id]
            attn_mask = [1] * len(input_ids)
            win_offsets = [(0, 0)] + full_offsets[win_start:win_end] + [(0, 0)]

            enc = {
                "input_ids": torch.tensor([input_ids]),
                "attention_mask": torch.tensor([attn_mask]),
            }
            if hasattr(m.config, "type_vocab_size") and m.config.type_vocab_size > 0:
                enc["token_type_ids"] = torch.zeros(1, len(input_ids), dtype=torch.long)

            with torch.no_grad():
                out = m(**enc)
                logits = out.logits
            if isinstance(logits, torch.Tensor) and getattr(logits, "is_meta", False):
                logger.error(
                    "Transformer returned meta logits (weights not on a real device). "
                    "If this persists, reinstall transformers or set SAFETENSORS/CUDA correctly.",
                )
                return [], None
            probs = torch.softmax(logits, dim=-1)[0]
            max_probs = probs.max(dim=-1).values.tolist()
            preds = logits.argmax(dim=-1)[0].tolist()

            ents, diag_c = _run_transformer_on_window(
                text, input_ids, attn_mask, win_offsets, max_probs, preds, idl,
                collect_diagnostics=collect_diagnostics,
            )
            all_window_entities.append(ents)
            all_diag.extend(diag_c)

        if len(all_window_entities) == 1:
            entities = all_window_entities[0]
        else:
            entities = _merge_window_entities(all_window_entities)

        diag: dict | None = None
        if collect_diagnostics:
            if all_diag:
                diag = {
                    "mean_prediction_confidence": round(
                        sum(all_diag) / len(all_diag), 4,
                    ),
                    "entity_token_predictions": len(all_diag),
                }
            else:
                diag = {
                    "mean_prediction_confidence": None,
                    "entity_token_predictions": 0,
                }
        return entities, diag
    except Exception:
        logger.warning("Transformer inference failed", exc_info=True)
        return [], None


_AR_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
_GARBAGE_TYPE_TOKENS = frozenset({
    "the", "The", "a", "A", "an", "An", "le", "Le", "la", "La",
    "les", "Les", "un", "Un", "une", "Une", "des", "Des", "du", "Du",
    "au", "Au", "aux", "Aux", "l", "L",
})
# Whole-span TYPE fragments often tagged from subword splits (compare lowercased).
_GARBAGE_TYPE_TOKENS_LOWER = frozenset({"age", "urt", "ne", "led"})
_LATIN_SHORT_SITE_TYPE = re.compile(r"^[A-Za-z]{1,2}$")
# Characters that may belong to the same lexical word (Latin, Arabic blocks, digits, apostrophes).
_WORD_INTERIOR_RE = re.compile(
    r"[0-9A-Za-z\u00C0-\u024F\u1E00-\u1EFF"
    r"\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF"
    r"\uFB50-\uFDFF\uFE70-\uFEFF''ʼ-]"
)


def _is_word_interior_char(ch: str) -> bool:
    return bool(ch) and _WORD_INTERIOR_RE.match(ch) is not None


def _snap_span_word_edges(text: str, start: int, end: int) -> tuple[int, int]:
    """Widen [start,end) to full tokenizer/word boundaries (reduces stray subword fragments)."""
    if start < 0:
        start = 0
    if end > len(text):
        end = len(text)
    if start >= end:
        return start, end
    s, e = start, end
    while s > 0 and _is_word_interior_char(text[s - 1]):
        s -= 1
    while e < len(text) and _is_word_interior_char(text[e]):
        e += 1
    return s, e


def _snap_entity_word_edges(text: str, ent: ExtractedEntity) -> ExtractedEntity:
    ns, ne = _snap_span_word_edges(text, ent.start, ent.end)
    if ns == ent.start and ne == ent.end:
        return ent
    return ent.model_copy(
        update={"start": ns, "end": ne, "word": text[ns:ne]},
    )


def _merge_adjacent_spans_same_label(
    text: str, entities: list[ExtractedEntity],
) -> list[ExtractedEntity]:
    """Merge consecutive same-label spans when only '', '-', or apostrophe sits between (subword glue)."""
    if len(entities) < 2:
        return entities
    ents = sorted(entities, key=lambda e: (e.start, e.end))
    out: list[ExtractedEntity] = []
    for e in ents:
        if (
            out
            and out[-1].label == e.label
            and e.start >= out[-1].end
        ):
            gap = text[out[-1].end : e.start]
            if not gap or gap in ("-", "\u2019", "'") or gap.isspace():
                prev = out[-1]
                ns, ne = prev.start, e.end
                out[-1] = prev.model_copy(
                    update={"end": ne, "word": text[ns:ne]},
                )
                continue
        out.append(e)
    return out


def _name_expansion_variants(name: str, label: str) -> list[str]:
    """Also match Arabic site names after ل ب و ف ك (e.g. لجميلة in text vs جميلة in catalog)."""
    if label != "SITE" or len(name) < 2 or not _AR_CHAR_RE.search(name):
        return [name]
    out = [name]
    for pre in "لبوفك":
        out.append(pre + name)
    return out


def _norm_span_key(s: str) -> str:
    """Lowercase + strip Latin accents + Arabic normalize (align with gazetteer logic)."""
    t = normalize_arabic(s)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return t.lower().strip()


def _snap_wilaya_site_spans(
    text: str, entities: list[ExtractedEntity],
) -> list[ExtractedEntity]:
    """
    Extend truncated WILAYA/SITE spans to full gazetteer names when the normalized
    span is a strict prefix of a known name and that name occurs overlapping in text
    (e.g. بجا → بجاية).
    """
    from app.ner.gazetteers import get_catalog, get_wilayas

    known: list[tuple[str, str, str, str | None]] = []
    for site in get_catalog():
        for name in [site["name_fr"], site["name_ar"]] + (site.get("aliases") or []):
            if name and len(name) > 1:
                known.append((name, "SITE", site["name_fr"], site.get("wikidata_id")))
    for w in get_wilayas():
        for name in wilaya_surface_names(w):
            if name and len(name) > 1:
                known.append((name, "WILAYA", w["name_fr"], None))
    known.sort(key=lambda x: -len(x[0]))

    out: list[ExtractedEntity] = []
    for ent in entities:
        if ent.label not in ("WILAYA", "SITE"):
            out.append(ent)
            continue
        span = text[ent.start : ent.end]
        span_n = _norm_span_key(span)
        best = ent
        for k_name, k_label, k_norm, k_wiki in known:
            if k_label != ent.label:
                continue
            kn = _norm_span_key(k_name)
            if len(k_name) <= len(span):
                continue
            if not kn.startswith(span_n) or len(span_n) < 2:
                continue
            p = 0
            found = False
            while True:
                i = text.find(k_name, p)
                if i < 0:
                    break
                if i < ent.end and i + len(k_name) > ent.start:
                    best = ent.model_copy(
                        update={
                            "start": i,
                            "end": i + len(k_name),
                            "word": text[i : i + len(k_name)],
                            "normalized": k_norm,
                            "wikidata_id": k_wiki,
                        },
                    )
                    found = True
                    break
                p = i + 1
            if found:
                break
        out.append(best)
    return out


def _sanitize_transformer_entities(
    text: str, entities: list[ExtractedEntity],
) -> list[ExtractedEntity]:
    """Drop obvious junk TYPE/ATTR spans; trim Darija 'f ' glued to WILAYA."""
    out: list[ExtractedEntity] = []
    for ent in entities:
        span = text[ent.start : ent.end]
        stripped = span.strip()
        if ent.label == "TYPE" and (
            stripped in _GARBAGE_TYPE_TOKENS
            or stripped.lower() in _GARBAGE_TYPE_TOKENS_LOWER
        ):
            continue
        if ent.label == "TYPE" and len(stripped) <= 2:
            continue
        if ent.label == "PERIOD" and len(stripped) < 2:
            continue
        if ent.label in ("SITE", "TYPE") and _LATIN_SHORT_SITE_TYPE.match(stripped):
            continue
        if ent.label == "ATTR" and len(stripped) < 3:
            continue
        if ent.label == "WILAYA":
            rm = re.match(r"^\s*[fF]\s+(.+)$", span) or re.match(
                r"^\s*[fF](\S.*)$", span
            )
            if rm:
                core = rm.group(1).strip()
                if core:
                    p = text.find(core, ent.start, min(ent.end + 8, len(text)))
                    if p >= ent.start:
                        ent = ent.model_copy(
                            update={
                                "start": p,
                                "end": p + len(core),
                                "word": text[p : p + len(core)],
                            }
                        )
        out.append(ent)
    return out


def _drop_type_overlapping_gazetteer_site(
    entities: list[ExtractedEntity],
    site_spans: list[tuple[int, int]],
) -> list[ExtractedEntity]:
    """Remove TYPE spans that overlap a gazetteer SITE (avoids Casbah SITE + TYPE)."""
    if not site_spans:
        return entities
    out: list[ExtractedEntity] = []
    for ent in entities:
        if ent.label != "TYPE":
            out.append(ent)
            continue
        overlaps_site = any(
            not (ent.end <= s or ent.start >= e) for s, e in site_spans
        )
        if not overlaps_site:
            out.append(ent)
    return out


def _expand_partial_entities(
    text: str, transformer_ents: list[ExtractedEntity]
) -> list[ExtractedEntity]:
    """
    Expand partial transformer predictions by matching against known
    entities from the tourism catalog and wilayas list.  If a predicted
    span is a substring of a known entity that appears in the text,
    expand the span to cover the full entity name.
    """
    from app.ner.gazetteers import get_catalog, get_wilayas

    known: list[tuple[str, str, str | None, str | None]] = []
    for site in get_catalog():
        for name in [site["name_fr"], site["name_ar"]] + site.get("aliases", []):
            if name and len(name) > 1:
                known.append((name, "SITE", site["name_fr"], site.get("wikidata_id")))
    for w in get_wilayas():
        for name in wilaya_surface_names(w):
            if name:
                known.append((name, "WILAYA", w["name_fr"], None))
    known.sort(key=lambda x: -len(x[0]))

    text_lower = text.lower()
    expanded: list[ExtractedEntity] = []
    used_ranges: list[tuple[int, int]] = []

    for ent in transformer_ents:
        best = ent
        for k_name, k_label, k_norm, k_wiki in known:
            if k_label != ent.label:
                continue
            for k_var in _name_expansion_variants(k_name, k_label):
                k_lower = k_var.lower()
                search_start = max(0, ent.start - len(k_var) - 4)
                search_end = min(len(text), ent.end + len(k_var) + 4)
                window = text_lower[search_start:search_end]
                idx = window.find(k_lower)
                if idx == -1:
                    continue
                full_start = search_start + idx
                full_end = full_start + len(k_var)
                if full_start <= ent.start and full_end >= ent.end:
                    clash = any(
                        not (full_end <= s or full_start >= e) for s, e in used_ranges
                    )
                    if not clash:
                        best = ExtractedEntity(
                            start=full_start,
                            end=full_end,
                            word=text[full_start:full_end],
                            label=k_label,
                            normalized=k_norm,
                            wikidata_id=k_wiki,
                        )
                        break
            if best is not ent:
                break

        clash = any(
            not (best.end <= s or best.start >= e) for s, e in used_ranges
        )
        if not clash:
            expanded.append(best)
            used_ranges.append((best.start, best.end))

    return expanded


def _gazetteer_to_entity(m: GazetteerMatch) -> ExtractedEntity:
    return ExtractedEntity(
        start=m.start,
        end=m.end,
        word=m.text,
        label=m.label,
        normalized=m.normalized,
        wikidata_id=m.wikidata_id,
        lat=m.lat,
        lon=m.lon,
    )


def _load_model_version_meta() -> dict:
    """Read version metadata from models/ner_tourism/version.json if present."""
    import json as _json
    meta_path = MODELS_DIR / "version.json"
    if meta_path.exists():
        try:
            return _json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def get_ner_model_profile() -> dict:
    """Static + runtime description of the NER stack for UI / API."""
    loaded = _try_load_model()
    labels = sorted(
        {v.replace("B-", "").replace("I-", "") for v in _ID2LABEL.values() if v != "O"}
    )
    if "SENTIMENT" not in labels:
        labels = sorted([*labels, "SENTIMENT"])
    version_meta = _load_model_version_meta()
    return {
        "transformer_loaded": loaded,
        "model_dir": str(MODELS_DIR),
        "model_backend": "onnx" if _MODEL_IS_ONNX else "pytorch",
        "entity_labels": labels,
        "version": version_meta.get("version"),
        "trained_at": version_meta.get("trained_at"),
        "base_model": version_meta.get("base_model", "UBC-NLP/MARBERTv2"),
        "corpus_stats": version_meta.get("corpus_stats"),
        "eval_metrics": version_meta.get("eval_metrics"),
        "pipeline_steps": [
            "Appariement gazetteer (wilayas, sites du catalogue, types, périodes, descripteurs)",
            "Modèle token-classification MARBERTv2 fine-tuné (PyTorch ou ONNX) si présent sous models/ner_tourism/ (ou export Kaggle …/kaggle/working/ner_tourism/)",
            "Post-traitement : filtrage TYPE/ATTR/PERIOD trop courts, extension SITE/WILAYA tronqués vers le gazetteer",
            "Validation sémantique ATTR/PERIOD à faible confiance (sentence-transformers)",
            "Fusion : entités modèle sans chevauchement avec le gazetteer",
            "Lexique darija / arabizi : étiquette SENTIMENT pour intensifs et compliments (sans chevauchement avec les autres entités).",
            "Analyse de sentiment (lexique bilingue FR / AR)",
            "Via l’API/UI : exécution des checkpoints comparables puis choix automatique du meilleur résultat (nombre d’entités, signal de sentiment, F1/accuracy enregistrés, diversité des étiquettes, confiance du transformeur).",
        ],
        "confidence_note": (
            "Chaque entité détectée par le transformeur porte un score de confiance "
            "(moyenne des probabilités softmax sur ses sous-mots). Les entités avec "
            "confiance < 0.6 sont marquées low_confidence. Les ATTR/PERIOD à faible "
            "confiance sont validés par similarité sémantique avant inclusion."
        ),
        "sentiment_note": (
            "Le sentiment est basé sur des mots-clés positifs / négatifs et la détection "
            "simple de négation (FR / AR). Le score est dans [-1, 1] lorsque des indices "
            "sont trouvés."
        ),
        "strengths": [
            "Couverture géographique et toponymique algérienne via gazetteer riche (wilayas, sites catalogue).",
            "Détection de types de sites et périodes alignés sur le référentiel patrimoine.",
            "Le transformeur capture des entités hors dictionnaire et des variantes d’écriture.",
            "Fenêtre glissante pour documents longs (pas de troncature à 512 tokens).",
            "Confiance par entité permettant aux consommateurs de filtrer les résultats.",
            "Locutions affectives darija / arabizi couvertes par un lexique SENTIMENT (spans) en complément du NER.",
        ],
        "weaknesses": [
            "Sans modèle NER chargé (voir répertoire affiché par l’API), seules les entités du gazetteer sont sûres.",
            "Textes très courts, bruités ou hors domaine touristique : plus d’erreurs.",
            "Sentiment par lexique : ironie, contexte fin ou mélange de langues peut fausser l’étiquette.",
        ],
    }


def extract_entities(
    text: str,
    *,
    diagnostics: bool = False,
    transformer_dir: Path | None = None,
) -> ExtractionResult:
    if not text or not text.strip():
        return ExtractionResult(text=text, entities=[], sentiment="inconnu")

    text = clean_text(text)

    gaz_matches = match_all(text)
    entities = [_gazetteer_to_entity(m) for m in gaz_matches]
    site_spans = [(m.start, m.end) for m in gaz_matches if m.label == "SITE"]

    bundle = None
    if transformer_dir is not None:
        bundle = _get_cached_bundle(transformer_dir)
        has_model = bundle is not None
        tm = tt = tidl = None
        if has_model:
            tm, tt, tidl, _ = bundle
    else:
        has_model = _try_load_model()
        tm = tt = tidl = None

    transformer_diag: dict | None = None
    if has_model:
        transformer_ents, transformer_diag = _run_transformer(
            text,
            collect_diagnostics=diagnostics,
            model=tm,
            tokenizer=tt,
            id2label=tidl,
        )
        transformer_ents = _sanitize_transformer_entities(text, transformer_ents)
        transformer_ents = [_snap_entity_word_edges(text, e) for e in transformer_ents]
        transformer_ents = _merge_adjacent_spans_same_label(text, transformer_ents)
        transformer_ents = _drop_type_overlapping_gazetteer_site(
            transformer_ents, site_spans
        )
        transformer_ents = _expand_partial_entities(text, transformer_ents)
        transformer_ents = _snap_wilaya_site_spans(text, transformer_ents)

        validated: list[ExtractedEntity] = []
        for te in transformer_ents:
            if te.low_confidence and te.label in ("ATTR", "PERIOD"):
                verdict = is_semantically_valid(te.word, te.label)
                if verdict is False:
                    continue
            validated.append(te)
        transformer_ents = validated

        gaz_spans = {(e.start, e.end) for e in entities}
        for te in transformer_ents:
            overlaps = any(
                not (te.end <= s or te.start >= e) for s, e in gaz_spans
            )
            if not overlaps:
                entities.append(te)

    entities.sort(key=lambda e: e.start)
    entities = append_sentiment_lexicon_entities(text, entities)
    entities.sort(key=lambda e: e.start)

    sentiment_label, sentiment_score = analyze_sentiment(text)

    ner_diag = None
    if diagnostics:
        mean_c = None
        n_tok = 0
        if transformer_diag:
            mean_c = transformer_diag.get("mean_prediction_confidence")
            n_tok = int(transformer_diag.get("entity_token_predictions") or 0)
        ner_diag = NerDiagnostics(
            transformer_loaded=has_model,
            transformer_ran=has_model,
            pipeline_mode=(
                "gazetteer+transformer" if has_model else "gazetteer"
            ),
            mean_prediction_confidence=mean_c,
            entity_token_predictions=n_tok,
        )

    return ExtractionResult(
        text=text,
        entities=entities,
        sentiment=sentiment_label,
        sentiment_score=sentiment_score,
        diagnostics=ner_diag,
    )


_EVAL_SCORE_CACHE: dict[str, float] = {}


def _model_eval_score(model_dir: Path) -> float:
    """Reported overall F1 (fallback: accuracy) from version.json, or 0."""
    key = str(model_dir.resolve())
    if key in _EVAL_SCORE_CACHE:
        return _EVAL_SCORE_CACHE[key]
    import json as _json

    score = 0.0
    meta_path = model_dir / "version.json"
    if meta_path.is_file():
        try:
            meta = _json.loads(meta_path.read_text(encoding="utf-8"))
            em = meta.get("eval_metrics") or {}
            f1 = em.get("overall_f1")
            acc = em.get("overall_accuracy")
            if f1 is not None:
                score = float(f1)
            elif acc is not None:
                score = float(acc)
        except (OSError, ValueError, TypeError):
            pass
    _EVAL_SCORE_CACHE[key] = score
    return score


def _ensemble_rank_key(run: NamedExtractionRun) -> tuple:
    """Higher tuple = better: entities, sentiment signal, eval score, label diversity, NER confidence."""
    ex = run.extraction
    assert ex is not None
    n = len(ex.entities)
    sent_ok = 1 if ex.sentiment != "inconnu" else 0
    sent_mag = abs(float(ex.sentiment_score or 0.0))
    ev = _model_eval_score(Path(run.path))
    div = len({e.label for e in ex.entities})
    conf = 0.0
    if ex.diagnostics and ex.diagnostics.mean_prediction_confidence is not None:
        conf = float(ex.diagnostics.mean_prediction_confidence)
    return (n, sent_ok, sent_mag, ev, div, conf)


def select_best_extraction_run(
    runs: list[NamedExtractionRun],
) -> tuple[NamedExtractionRun | None, ModelSelectionMeta | None]:
    """Pick the best model run for ensemble display."""
    valid = [r for r in runs if r.extraction is not None]
    if not valid:
        return None, None

    ranked = sorted(valid, key=_ensemble_rank_key, reverse=True)
    best = ranked[0]
    second = ranked[1] if len(ranked) > 1 else None

    kb = _ensemble_rank_key(best)
    if second is None:
        reason_fr = "Seule extraction disponible parmi les modèles."
    else:
        ks = _ensemble_rank_key(second)
        if kb[0] > ks[0]:
            reason_fr = f"Plus d’entités extraites ({kb[0]} vs {ks[0]} pour le suivant)."
        elif kb[1] > ks[1] or (kb[1] == ks[1] and kb[2] > ks[2]):
            reason_fr = (
                "Même nombre d’entités — signal de sentiment plus fort "
                f"(étiquette {'connue' if kb[1] else 'inconnue'}, |score| = {kb[2]:.2f})."
            )
        elif kb[3] > ks[3]:
            reason_fr = (
                "Même nombre d’entités — meilleur F1 (ou exactitude) rapporté après entraînement "
                f"({kb[3]:.4f})."
            )
        elif kb[4] > ks[4]:
            reason_fr = (
                f"Même nombre d’entités — plus de types d’étiquettes distincts ({kb[4]} vs {ks[4]})."
            )
        elif kb[5] > ks[5]:
            reason_fr = (
                "Même nombre d’entités — confiance moyenne plus élevée sur le transformeur."
            )
        else:
            reason_fr = "Ex æquo — premier modèle retenu dans l’ordre de comparaison."

    meta = ModelSelectionMeta(
        chosen_run_id=best.id,
        chosen_run_name=best.name,
        reason_fr=reason_fr,
    )
    return best, meta


def _span_iou(r1: tuple[int, int], r2: tuple[int, int]) -> float:
    s1, e1 = r1
    s2, e2 = r2
    inter = max(0, min(e1, e2) - max(s1, s2))
    if inter <= 0:
        return 0.0
    union = (e1 - s1) + (e2 - s2) - inter
    if union <= 0:
        return 0.0
    return inter / union


def _entity_substantial_overlap(a: ExtractedEntity, b: ExtractedEntity) -> bool:
    if _span_iou((a.start, a.end), (b.start, b.end)) >= 0.12:
        return True
    if a.start <= b.start and a.end >= b.end:
        return True
    if b.start <= a.start and b.end >= a.end:
        return True
    return False


def _resolve_overlapping_same_label(entities: list[ExtractedEntity]) -> list[ExtractedEntity]:
    if len(entities) <= 1:
        return sorted(entities, key=lambda e: e.start)
    scored = sorted(
        entities,
        key=lambda e: (
            -(e.end - e.start),
            -(e.confidence or 0.0),
            e.start,
        ),
    )
    kept: list[ExtractedEntity] = []
    for e in scored:
        conflict = False
        for k in kept:
            if e.label != k.label:
                continue
            if e.end <= k.start or e.start >= k.end:
                continue
            conflict = True
            break
        if not conflict:
            kept.append(e)
    kept.sort(key=lambda e: e.start)
    return kept


def merge_multi_model_extractions(
    text: str,
    chosen: ExtractionResult,
    runs: list[NamedExtractionRun],
) -> ExtractionResult:
    """After the winning checkpoint is picked: union other models’ entities, enrich from NER Tourism."""
    by_run: dict[str, list[ExtractedEntity]] = {}
    for run in runs:
        if run.extraction and run.extraction.entities:
            by_run[run.id] = list(run.extraction.entities)

    note_parts: list[str] = []

    if len(by_run) <= 1:
        if chosen.sentiment != "inconnu":
            note_parts.append(
                f"Polarité (lexique sur le texte entier) : {chosen.sentiment} "
                f"(score {chosen.sentiment_score:.2f}).",
            )
        merge_note = " ".join(note_parts) if note_parts else None
        return chosen.model_copy(update={"ensemble_merge_note": merge_note})

    merged_list = [e.model_copy() for e in chosen.entities]
    n_added = 0
    n_enrich_norm = 0
    n_enrich_wiki = 0
    n_extend = 0

    enriched: list[ExtractedEntity] = []
    for m in merged_list:
        before_norm = m.normalized
        before_wiki = m.wikidata_id
        orig_len = m.end - m.start
        best = m.model_copy()

        candidates: list[tuple[str, ExtractedEntity]] = []
        for rid, ents in by_run.items():
            for e in ents:
                if _entity_substantial_overlap(best, e):
                    candidates.append((rid, e))

        for rid, e in candidates:
            if rid == "ner_tourism":
                u: dict = {}
                if e.normalized and not best.normalized:
                    u["normalized"] = e.normalized
                if e.wikidata_id and not best.wikidata_id:
                    u["wikidata_id"] = e.wikidata_id
                if e.lat is not None and best.lat is None:
                    u["lat"] = e.lat
                if e.lon is not None and best.lon is None:
                    u["lon"] = e.lon
                if u:
                    best = best.model_copy(update=u)

        for _rid, e in candidates:
            if e.label != best.label:
                continue
            if e.start <= best.start and e.end >= best.end and (e.end - e.start) > (best.end - best.start):
                best = best.model_copy(
                    update={
                        "start": e.start,
                        "end": e.end,
                        "word": text[e.start : e.end],
                    },
                )

        if not before_norm and best.normalized:
            n_enrich_norm += 1
        if not before_wiki and best.wikidata_id:
            n_enrich_wiki += 1
        if (best.end - best.start) > orig_len:
            n_extend += 1

        enriched.append(best)
    merged_list = enriched

    existing_keys = {(_norm_span_key(e.word), e.label) for e in merged_list}
    for run in runs:
        if not run.extraction:
            continue
        for e in run.extraction.entities:
            if any(_entity_substantial_overlap(e, m) for m in merged_list):
                continue
            key = (_norm_span_key(e.word), e.label)
            if key in existing_keys:
                continue
            merged_list.append(e.model_copy())
            existing_keys.add(key)
            n_added += 1

    merged_list = _resolve_overlapping_same_label(merged_list)
    merged_list.sort(key=lambda e: e.start)

    if n_added:
        note_parts.append(f"{n_added} entité(s) ajoutée(s) depuis d’autres checkpoints.")
    if n_enrich_norm or n_enrich_wiki:
        note_parts.append(
            f"Enrichissement NER Tourism : {n_enrich_norm} normalisation(s), {n_enrich_wiki} lien(s) Wikidata.",
        )
    if n_extend:
        note_parts.append(
            f"{n_extend} mention(s) élargie(s) pour couvrir des mots entiers (fragments regroupés).",
        )

    if chosen.sentiment != "inconnu":
        note_parts.append(
            f"Polarité (lexique sur le texte entier) : {chosen.sentiment} "
            f"(score {chosen.sentiment_score:.2f}).",
        )

    merge_note = " ".join(note_parts) if note_parts else None
    return chosen.model_copy(
        update={"entities": merged_list, "ensemble_merge_note": merge_note},
    )


def compare_extractions_all_models(text: str) -> CompareExtractionsResponse:
    """Run the full NER pipeline once per registered comparison checkpoint (same cleaned text)."""
    if not text or not text.strip():
        return CompareExtractionsResponse(text=text.strip(), runs=[])

    cleaned = clean_text(text)
    runs: list[NamedExtractionRun] = []
    for mid, mname, mpath in COMPARISON_MODEL_ENTRIES:
        bundle = _get_cached_bundle(mpath)
        load_error = None
        if bundle is None:
            load_error = (
                "Modèle non chargé : répertoire absent, fichiers incomplets, "
                "ou architecture non reconnue par AutoModelForTokenClassification."
            )
        try:
            extraction = extract_entities(
                cleaned, diagnostics=True, transformer_dir=mpath,
            )
        except Exception as e:
            logger.exception("compare_extractions_all_models failed for %s", mid)
            runs.append(
                NamedExtractionRun(
                    id=mid,
                    name=mname,
                    path=str(mpath),
                    extraction=None,
                    load_error=load_error or str(e),
                ),
            )
            continue
        runs.append(
            NamedExtractionRun(
                id=mid,
                name=mname,
                path=str(mpath),
                extraction=extraction,
                load_error=load_error,
            ),
        )
    chosen_run, selection = select_best_extraction_run(runs)
    chosen: ExtractionResult | None = None
    if chosen_run and chosen_run.extraction is not None:
        ex = chosen_run.extraction.model_copy(
            update={
                "ensemble_model_id": chosen_run.id,
                "ensemble_model_name": chosen_run.name,
                "ensemble_selection_note": selection.reason_fr if selection else None,
            },
        )
        chosen = merge_multi_model_extractions(cleaned, ex, runs)
    return CompareExtractionsResponse(
        text=cleaned, runs=runs, chosen=chosen, selection=selection,
    )


def extract_with_ensemble(text: str, *, diagnostics: bool = False) -> ExtractionResult:
    """Run all checkpoints, select the best extraction, strip diagnostics unless requested."""
    cmp = compare_extractions_all_models(text)
    if cmp.chosen:
        out = cmp.chosen
        if not diagnostics:
            out = out.model_copy(update={"diagnostics": None})
        return out
    return extract_entities(text, diagnostics=diagnostics)
