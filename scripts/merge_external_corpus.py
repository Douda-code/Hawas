"""
Merge hand-added sources into data/corpus/dataset.jsonl and re-split train/dev/test.

Expects:
  - data/corpus.jsonl          Wikipedia-style export (LOC / TYPE / PERIOD / MISC)
  - data/merged2.xlsx          Columns: id, text, entities (surface:LABEL;...), sentiment

Does NOT read data/annotation.py (lexicon lists only — not training rows).

Deduplication: same rule as dataset.deduplicate — first occurrence wins by exact ``text`` (strip).

Usage (from repo root):
  py -3 scripts/merge_external_corpus.py
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

# `scripts/` on path when running as scripts/merge_*.py
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from dataset.annotation import build_entity_patterns
from dataset.config import CORPUS, DATA, load_all
from dataset.dataset import (
    clean_corpus,
    deduplicate,
    enrich_examples_second_pass,
    print_dataset_stats,
    rebalance_splits_for_real_eval,
    remove_train_eval_text_leaks,
    stratified_split,
    validate,
    write_jsonl,
)
from dataset.elnerdz import _build_loc_lookup, _norm
from dataset.sentiment_enrichment import enrich_examples_with_sentiment
from dataset.templates import make_id

try:
    from openpyxl import load_workbook
except ImportError as e:
    raise SystemExit(
        "openpyxl is required: pip install openpyxl",
    ) from e

CORPUS_JSONL = DATA / "corpus.jsonl"
MERGED_XLSX = DATA / "merged2.xlsx"


def _load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _convert_wikipedia_export_row(
    row: dict,
    loc_lookup: dict[str, tuple[str, str]],
) -> dict | None:
    """Map LOC→SITE/WILAYA, MISC→ATTR; drop unknown labels."""
    text = row.get("text") or ""
    if not text.strip():
        return None
    mapped: list[dict] = []
    text_len = len(text)
    for ent in row.get("entities") or []:
        lbl = (ent.get("label") or "").strip()
        start = ent.get("start")
        end = ent.get("end")
        if start is None or end is None:
            continue
        if start < 0 or end > text_len or start >= end:
            continue
        word = ent.get("word") or text[start:end]
        span_norm = _norm(text[start:end])
        if _norm(word) != span_norm:
            continue

        if lbl == "LOC":
            hit = loc_lookup.get(_norm(word))
            if not hit:
                continue
            new_lbl, _canon = hit
        elif lbl == "TYPE":
            new_lbl = "TYPE"
        elif lbl == "PERIOD":
            new_lbl = "PERIOD"
        elif lbl == "MISC":
            new_lbl = "ATTR"
        else:
            continue

        mapped.append({
            "start": int(start),
            "end": int(end),
            "label": new_lbl,
            "word": word,
        })

    mapped.sort(key=lambda e: e["start"])
    rid = row.get("id") or make_id(text, "wiki_import")
    out = {
        "id": rid,
        "text": text,
        "entities": mapped,
        "lang": row.get("lang") or "ar",
        "source": "wikipedia",
    }
    if "sentiment" in row:
        out["sentiment"] = row["sentiment"]
    return out


def _non_overlapping(ents: list[dict]) -> list[dict]:
    if not ents:
        return []
    ents = sorted(ents, key=lambda e: (e["start"], -(e["end"] - e["start"])))
    out: list[dict] = []
    last_end = -1
    for e in ents:
        if e["start"] >= last_end:
            out.append(e)
            last_end = e["end"]
    return out


def _parse_merged_xlsx_row(
    text: str,
    ent_cell: str | None,
) -> list[dict]:
    """
    Parse ``surface:LABEL`` pairs separated by ``;``.
    Skips PER (not in Hawas NER schema). Maps known labels to SITE/WILAYA/TYPE/PERIOD/ATTR.
    """
    if not ent_cell or not isinstance(ent_cell, str):
        return []
    allowed = {
        "SITE": "SITE",
        "WILAYA": "WILAYA",
        "TYPE": "TYPE",
        "PERIOD": "PERIOD",
        "ATTR": "ATTR",
        "LOC": "SITE",
        "MISC": "ATTR",
    }
    raw: list[dict] = []
    for chunk in ent_cell.split(";"):
        chunk = chunk.strip()
        if ":" not in chunk:
            continue
        surface, label = chunk.rsplit(":", 1)
        surface, label = surface.strip(), label.strip()
        if label == "PER" or not surface:
            continue
        tgt = allowed.get(label)
        if not tgt:
            continue
        idx = text.find(surface)
        if idx < 0:
            continue
        raw.append({
            "start": idx,
            "end": idx + len(surface),
            "label": tgt,
            "word": surface,
        })
    return _non_overlapping(raw)


def _load_merged_xlsx(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    wb = load_workbook(path, data_only=True)
    ws = wb.active
    out: list[dict] = []
    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True)):
        if not row or row[1] is None:
            continue
        rid, text, ent_cell = row[0], row[1], row[2] if len(row) > 2 else None
        sent_cell = row[3] if len(row) > 3 else None
        text = str(text).strip()
        if not text:
            continue
        ents = _parse_merged_xlsx_row(text, ent_cell if isinstance(ent_cell, str) else None)
        if not ents:
            continue
        oid = f"merged_{rid}" if rid is not None else make_id(text, "merged")
        rec = {
            "id": str(oid),
            "text": text,
            "entities": ents,
            "lang": "multi",
            "source": "merged_xlsx",
        }
        if sent_cell is not None and str(sent_cell).strip():
            rec["sentiment"] = str(sent_cell).strip()
        out.append(rec)
    return out


def main():
    parser = argparse.ArgumentParser(description="Merge corpus.jsonl + merged2 into corpus")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--no-eval-rebalance",
        action="store_true",
        help="Same as build_tourism_dataset — disable dev/test real-source rebalance",
    )
    args = parser.parse_args()
    random.seed(args.seed)

    print("Loading reference data (gazetteer) ...")
    catalog, wilayas, lexicon, _wm, _tm, _pm = load_all()
    loc_lookup = _build_loc_lookup(catalog, wilayas)

    base_path = CORPUS / "dataset.jsonl"
    if not base_path.is_file():
        raise SystemExit(f"Missing {base_path}")

    print(f"Loading {base_path.name} ...")
    merged: list[dict] = _load_jsonl(base_path)
    seen_text = {ex["text"].strip() for ex in merged}
    print(f"  {len(merged)} examples (base)")

    if CORPUS_JSONL.is_file():
        print(f"Loading {CORPUS_JSONL} ...")
        wiki_conv: list[dict] = []
        for row in _load_jsonl(CORPUS_JSONL):
            ex = _convert_wikipedia_export_row(row, loc_lookup)
            if not ex:
                continue
            t = ex["text"].strip()
            if t in seen_text:
                continue
            seen_text.add(t)
            wiki_conv.append(ex)
        merged.extend(wiki_conv)
        print(f"  +{len(wiki_conv)} new (after text dedup)")
    else:
        print(f"  (skip) {CORPUS_JSONL} not found")

    if MERGED_XLSX.is_file():
        print(f"Loading {MERGED_XLSX} ...")
        xlsx_rows = _load_merged_xlsx(MERGED_XLSX)
        added = 0
        for ex in xlsx_rows:
            t = ex["text"].strip()
            if t in seen_text:
                continue
            seen_text.add(t)
            merged.append(ex)
            added += 1
        print(f"  +{added} new rows (PER-only rows skipped; text dedup)")
    else:
        print(f"  (skip) {MERGED_XLSX} not found")

    merged = deduplicate(merged)
    print(f"Total after deduplicate: {len(merged)}")

    patterns = build_entity_patterns(catalog, wilayas, lexicon)
    n_added = enrich_examples_second_pass(merged, patterns)
    print(f"Second-pass annotation: +{n_added} entity spans merged")

    print("Cleaning and normalizing text ...")
    merged = clean_corpus(merged)

    print("Validating spans ...")
    merged = validate(merged)

    print("Attaching document sentiment + SENTIMENT spans ...")
    merged = enrich_examples_with_sentiment(merged)
    merged = validate(merged)

    print_dataset_stats(merged, "Full dataset")

    train, dev, test = stratified_split(merged)
    if not args.no_eval_rebalance:
        rr = random.Random(args.seed + 777)
        train, dev, test = rebalance_splits_for_real_eval(train, dev, test, rng=rr)
    train = remove_train_eval_text_leaks(train, dev, test)

    write_jsonl(CORPUS / "dataset.jsonl", merged)
    write_jsonl(CORPUS / "train.jsonl", train)
    write_jsonl(CORPUS / "dev.jsonl", dev)
    write_jsonl(CORPUS / "test.jsonl", test)

    print(f"\nWritten to {CORPUS}/")
    print(f"  dataset.jsonl  {len(merged)}")
    print(f"  train.jsonl    {len(train)}")
    print(f"  dev.jsonl      {len(dev)}")
    print(f"  test.jsonl     {len(test)}")


if __name__ == "__main__":
    main()
