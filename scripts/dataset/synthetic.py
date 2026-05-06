"""
Synthetic data generation: template-driven examples, hand-crafted boundary
cases, multi-site comparisons, catalog descriptions, and negative examples.
"""
from __future__ import annotations

import re
import random

from .config import ENTITY_KEY_MAP
from .templates import (
    _PH, fill_template, make_id,
    vals_fr, vals_ar, vals_darija_ar, vals_darija_lat, vals_codesw,
    TEMPLATES_FR, TEMPLATES_AR, TEMPLATES_DARIJA_AR, TEMPLATES_DARIJA_LAT,
    TEMPLATES_CODESW,
    TEMPLATES_ATTR_FOCUS_FR, TEMPLATES_ATTR_FOCUS_AR, TEMPLATES_ATTR_FOCUS_DARIJA,
    TEMPLATES_PERIOD_FOCUS_FR, TEMPLATES_PERIOD_FOCUS_AR, TEMPLATES_PERIOD_FOCUS_DARIJA,
    NEGATIVES_FR, NEGATIVES_AR, NEGATIVES_DARIJA,
    NEGATIVES_PERIOD_TRAPS, NEGATIVES_ATTR_TRAPS,
)


def _has_required(template: str, values: dict[str, str]) -> bool:
    """Check all referenced placeholders have non-empty values."""
    for m in _PH.finditer(template):
        key = m.group(1)
        if key not in values or not values[key]:
            return False
    return True


def _entities_from_ordered_markers(
    text: str, ordered: list[tuple[str, str]],
) -> list[dict]:
    """
    Build entity dicts from (substring, label) pairs in **left-to-right** order
    of first occurrence when scanning forward (handles duplicate wilaya names).
    If a substring is not found forward, it is skipped rather than falling
    back to position 0 (which would produce wrong span positions).
    """
    entities: list[dict] = []
    search_from = 0
    for substr, lab in ordered:
        i = text.find(substr, search_from)
        if i < 0:
            continue
        entities.append({
            "start": i, "end": i + len(substr),
            "label": lab, "word": substr,
        })
        search_from = i + len(substr)
    entities.sort(key=lambda e: e["start"])
    return entities


def hand_casbah_alger_wilaya_examples() -> list[dict]:
    """
    Disambiguate SITE vs WILAYA when the official site name embeds the wilaya
    (e.g. catalog "Casbah d'Alger" as one SITE teaches I-SITE through "Alger").
    """
    rows: list[tuple[str, list[tuple[str, str]], str]] = [
        (
            "La Casbah d'Alger est un monument de l'époque ottoman.",
            [("La Casbah", "SITE"), ("Alger", "WILAYA")],
            "fr",
        ),
        (
            "La Casbah d'Alger est classée UNESCO ; elle relève de la wilaya d'Alger.",
            [("La Casbah", "SITE"), ("Alger", "WILAYA")],
            "fr",
        ),
        (
            "À Alger, la Casbah est un site incontournable de la wilaya d'Alger.",
            [("Alger", "WILAYA"), ("Casbah", "SITE"), ("Alger", "WILAYA")],
            "fr",
        ),
        (
            "Le site de la Casbah d'Alger se visite dans la capitale, wilaya d'Alger.",
            [("Casbah", "SITE"), ("Alger", "WILAYA")],
            "fr",
        ),
        (
            "القصبة في ولاية الجزائر من أهم المعالم العثمانية بالعاصمة.",
            [("القصبة", "SITE"), ("الجزائر", "WILAYA")],
            "ar",
        ),
        (
            "قصبة الجزائر معلم تاريخي؛ الإدارة تابعة لولاية الجزائر.",
            [("قصبة الجزائر", "SITE"), ("الجزائر", "WILAYA")],
            "ar",
        ),
        (
            "J'ai visité la Casbah f Alger, c'est dans la wilaya d'Alger wallah.",
            [("Casbah", "SITE"), ("Alger", "WILAYA"), ("Alger", "WILAYA")],
            "dz_codesw",
        ),
    ]
    out: list[dict] = []
    for text, markers, lang in rows:
        ents = _entities_from_ordered_markers(text, markers)
        if not ents:
            continue
        out.append({
            "id": make_id(text, "cw"),
            "text": text,
            "entities": ents,
            "lang": lang,
            "source": "synthetic",
        })
    return out


def hand_ner_boundary_fix_examples() -> list[dict]:
    """
    Fix systematic errors: ل+site, f+wilaya bleed, English Casbah as TYPE,
    French TYPE as whole 'site archéologique', Tipaza-style duplicates.
    """
    rows: list[tuple[str, list[tuple[str, str]], str]] = [
        (
            "Timgad est un site archéologique situé dans la wilaya de Batna.",
            [("Timgad", "SITE"), ("site archéologique", "TYPE"), ("Batna", "WILAYA")],
            "fr",
        ),
        (
            "روحنا لجميلة في ولاية سطيف، بزاف زوينة.",
            [("جميلة", "SITE"), ("سطيف", "WILAYA")],
            "dz_ar",
        ),
        (
            "روحنا لجميلة في سطيف، بزاف زوينة.",
            [("جميلة", "SITE"), ("سطيف", "WILAYA")],
            "dz_ar",
        ),
        (
            "Wallah لجميلة في ولاية سطيف تستاهل الزيارة.",
            [("جميلة", "SITE"), ("سطيف", "WILAYA")],
            "dz_ar",
        ),
        (
            "Ro7na l Djémila f Sétif, bzaf zwina.",
            [("Djémila", "SITE"), ("Sétif", "WILAYA")],
            "dz_lat",
        ),
        (
            "Zorna l Tipaza f Tipaza, kayna des mosaiques 3ajiba.",
            [("Tipaza", "SITE"), ("Tipaza", "WILAYA")],
            "dz_lat",
        ),
        (
            "J'ai visité Djémila f Sétif, c'est incroyable wallah.",
            [("Djémila", "SITE"), ("Sétif", "WILAYA")],
            "dz_codesw",
        ),
        (
            "J'ai visité Djémila à Sétif, monument magnifique.",
            [("Djémila", "SITE"), ("Sétif", "WILAYA")],
            "fr",
        ),
        (
            "زرنا طاسيلي ناجر في ولاية إليزي، موقع رائع من العصر ما قبل التاريخ.",
            [("طاسيلي ناجر", "SITE"), ("إليزي", "WILAYA"), ("ما قبل التاريخ", "PERIOD")],
            "ar",
        ),
        (
            "والله تيبازة في تيبازة تستاهل الزيارة، خاصة الفسيفساء.",
            [("تيبازة", "SITE"), ("تيبازة", "WILAYA"), ("الفسيفساء", "ATTR")],
            "dz_ar",
        ),
        (
            "Le site de Tipaza à Tipaza offre des mosaïques remarquables.",
            [("Tipaza", "SITE"), ("Tipaza", "WILAYA"), ("mosaïques", "ATTR")],
            "fr",
        ),
    ]
    out: list[dict] = []
    for text, markers, lang in rows:
        ents = _entities_from_ordered_markers(text, markers)
        if not ents:
            continue
        out.append({
            "id": make_id(text, "nb"),
            "text": text,
            "entities": ents,
            "lang": lang,
            "source": "synthetic",
        })
    return out


def generate_synthetic(catalog, wilaya_map, type_map, period_map, lexicon,
                       variants: int = 1) -> list[dict]:
    examples: list[dict] = []

    for site in catalog:
        for _ in range(variants):
            # French
            v = vals_fr(site, wilaya_map, type_map, period_map, lexicon)
            for tpl in TEMPLATES_FR:
                if not _has_required(tpl, v):
                    continue
                text, ents = fill_template(tpl, v)
                if ents:
                    examples.append({
                        "id": make_id(text, "fr"),
                        "text": text, "entities": ents,
                        "lang": "fr", "source": "synthetic",
                    })
                v = vals_fr(site, wilaya_map, type_map, period_map, lexicon)

            # Arabic (MSA)
            v = vals_ar(site, wilaya_map, type_map, period_map, lexicon)
            for tpl in TEMPLATES_AR:
                if not _has_required(tpl, v):
                    continue
                text, ents = fill_template(tpl, v)
                if ents:
                    examples.append({
                        "id": make_id(text, "ar"),
                        "text": text, "entities": ents,
                        "lang": "ar", "source": "synthetic",
                    })
                v = vals_ar(site, wilaya_map, type_map, period_map, lexicon)

            # Darija (Arabic script)
            v = vals_darija_ar(site, wilaya_map, type_map, period_map, lexicon)
            for tpl in TEMPLATES_DARIJA_AR:
                if not _has_required(tpl, v):
                    continue
                text, ents = fill_template(tpl, v)
                if ents:
                    examples.append({
                        "id": make_id(text, "dz_ar"),
                        "text": text, "entities": ents,
                        "lang": "dz_ar", "source": "synthetic",
                    })
                v = vals_darija_ar(site, wilaya_map, type_map, period_map, lexicon)

            # Darija (Arabizi / Latin)
            v = vals_darija_lat(site, wilaya_map, type_map, period_map, lexicon)
            for tpl in TEMPLATES_DARIJA_LAT:
                if not _has_required(tpl, v):
                    continue
                text, ents = fill_template(tpl, v)
                if ents:
                    examples.append({
                        "id": make_id(text, "dz_lat"),
                        "text": text, "entities": ents,
                        "lang": "dz_lat", "source": "synthetic",
                    })
                v = vals_darija_lat(site, wilaya_map, type_map, period_map, lexicon)

            # Code-switching (French + Darija mix)
            v = vals_codesw(site, wilaya_map, type_map, period_map, lexicon)
            for tpl in TEMPLATES_CODESW:
                if not _has_required(tpl, v):
                    continue
                text, ents = fill_template(tpl, v)
                if ents:
                    examples.append({
                        "id": make_id(text, "codesw"),
                        "text": text, "entities": ents,
                        "lang": "dz_codesw", "source": "synthetic",
                    })
                v = vals_codesw(site, wilaya_map, type_map, period_map, lexicon)

    # ATTR-focused templates (extra diversity for under-represented label)
    for site in catalog:
        for tpl in TEMPLATES_ATTR_FOCUS_FR:
            v = vals_fr(site, wilaya_map, type_map, period_map, lexicon)
            if not _has_required(tpl, v):
                continue
            text, ents = fill_template(tpl, v)
            if ents:
                examples.append({
                    "id": make_id(text, "attr_fr"),
                    "text": text, "entities": ents,
                    "lang": "fr", "source": "synthetic",
                })
        for tpl in TEMPLATES_ATTR_FOCUS_AR:
            v = vals_ar(site, wilaya_map, type_map, period_map, lexicon)
            if not _has_required(tpl, v):
                continue
            text, ents = fill_template(tpl, v)
            if ents:
                examples.append({
                    "id": make_id(text, "attr_ar"),
                    "text": text, "entities": ents,
                    "lang": "ar", "source": "synthetic",
                })
        for tpl in TEMPLATES_ATTR_FOCUS_DARIJA:
            v = vals_darija_ar(site, wilaya_map, type_map, period_map, lexicon)
            if not _has_required(tpl, v):
                continue
            text, ents = fill_template(tpl, v)
            if ents:
                examples.append({
                    "id": make_id(text, "attr_dz"),
                    "text": text, "entities": ents,
                    "lang": "dz_ar", "source": "synthetic",
                })

    # PERIOD-focused templates
    for site in catalog:
        for tpl in TEMPLATES_PERIOD_FOCUS_FR:
            v = vals_fr(site, wilaya_map, type_map, period_map, lexicon)
            if not _has_required(tpl, v):
                continue
            text, ents = fill_template(tpl, v)
            if ents:
                examples.append({
                    "id": make_id(text, "per_fr"),
                    "text": text, "entities": ents,
                    "lang": "fr", "source": "synthetic",
                })
        for tpl in TEMPLATES_PERIOD_FOCUS_AR:
            v = vals_ar(site, wilaya_map, type_map, period_map, lexicon)
            if not _has_required(tpl, v):
                continue
            text, ents = fill_template(tpl, v)
            if ents:
                examples.append({
                    "id": make_id(text, "per_ar"),
                    "text": text, "entities": ents,
                    "lang": "ar", "source": "synthetic",
                })
        for tpl in TEMPLATES_PERIOD_FOCUS_DARIJA:
            v = vals_darija_ar(site, wilaya_map, type_map, period_map, lexicon)
            if not _has_required(tpl, v):
                continue
            text, ents = fill_template(tpl, v)
            if ents:
                examples.append({
                    "id": make_id(text, "per_dz"),
                    "text": text, "entities": ents,
                    "lang": "dz_ar", "source": "synthetic",
                })

    examples.extend(hand_casbah_alger_wilaya_examples())
    examples.extend(hand_ner_boundary_fix_examples())

    # Description-based examples (high-quality natural text)
    for site in catalog:
        w = wilaya_map.get(site["wilaya_code"], {})
        for lang_key, name_key, desc_key, wname_key, lid in [
            ("fr", "name_fr", "description_fr", "name_fr", "desc_fr"),
            ("ar", "name_ar", "description_ar", "name_ar", "desc_ar"),
        ]:
            desc = site.get(desc_key, "")
            name = site.get(name_key, "")
            wname = w.get(wname_key, "")
            if not desc or not name:
                continue
            text = f"{name}, wilaya de {wname}. {desc}" if lang_key == "fr" \
                else f"{name}، ولاية {wname}. {desc}"
            ents = [{"start": 0, "end": len(name), "label": "SITE", "word": name}]
            sep = "wilaya de " if lang_key == "fr" else "ولاية "
            idx = text.find(sep)
            if idx >= 0 and wname:
                ws = idx + len(sep)
                we = ws + len(wname)
                ents.append({"start": ws, "end": we, "label": "WILAYA", "word": wname})
            ents.sort(key=lambda e: e["start"])
            examples.append({
                "id": make_id(text, lid),
                "text": text, "entities": ents,
                "lang": lang_key, "source": "catalog_desc",
            })

    # Negative examples (no entities)
    for text in NEGATIVES_FR:
        examples.append({
            "id": make_id(text, "neg_fr"),
            "text": text, "entities": [],
            "lang": "fr", "source": "negative",
        })
    for text in NEGATIVES_AR:
        examples.append({
            "id": make_id(text, "neg_ar"),
            "text": text, "entities": [],
            "lang": "ar", "source": "negative",
        })
    for text in NEGATIVES_DARIJA:
        examples.append({
            "id": make_id(text, "neg_dz"),
            "text": text, "entities": [],
            "lang": "dz", "source": "negative",
        })
    for text in NEGATIVES_PERIOD_TRAPS:
        examples.append({
            "id": make_id(text, "neg_per"),
            "text": text, "entities": [],
            "lang": "fr", "source": "negative",
        })
    for text in NEGATIVES_ATTR_TRAPS:
        examples.append({
            "id": make_id(text, "neg_attr"),
            "text": text, "entities": [],
            "lang": "fr", "source": "negative",
        })
    # Multi-site comparisons (sites in the same wilaya)
    by_wilaya: dict[str, list] = {}
    for s in catalog:
        by_wilaya.setdefault(s["wilaya_code"], []).append(s)
    for wcode, sites in by_wilaya.items():
        if len(sites) < 2:
            continue
        w = wilaya_map.get(wcode, {})
        for i in range(len(sites)):
            for j in range(i + 1, len(sites)):
                s1, s2 = sites[i], sites[j]
                # French multi-site
                tpl_fr = (
                    "La wilaya de {WILAYA} abrite deux sites remarquables : "
                    "{SITE1} et {SITE2}."
                )
                v = {"WILAYA": w.get("name_fr", ""),
                     "SITE1": s1["name_fr"], "SITE2": s2["name_fr"]}
                text, ents = fill_template(tpl_fr, v)
                ents_fixed = []
                for e in ents:
                    lbl = "WILAYA" if e["label"] == "WILAYA" else "SITE"
                    ents_fixed.append({**e, "label": lbl})
                if ents_fixed:
                    examples.append({
                        "id": make_id(text, "multi_fr"),
                        "text": text, "entities": ents_fixed,
                        "lang": "fr", "source": "synthetic_multi",
                    })
                # Arabic multi-site
                tpl_ar = "تضم ولاية {WILAYA} موقعين بارزين: {SITE1} و{SITE2}."
                v = {"WILAYA": w.get("name_ar", ""),
                     "SITE1": s1["name_ar"], "SITE2": s2["name_ar"]}
                text, ents = fill_template(tpl_ar, v)
                ents_fixed = []
                for e in ents:
                    lbl = "WILAYA" if e["label"] == "WILAYA" else "SITE"
                    ents_fixed.append({**e, "label": lbl})
                if ents_fixed:
                    examples.append({
                        "id": make_id(text, "multi_ar"),
                        "text": text, "entities": ents_fixed,
                        "lang": "ar", "source": "synthetic_multi",
                    })

    return examples
