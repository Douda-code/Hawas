"""
Dataset assembly: deduplication, text cleaning, second-pass enrichment,
validation, stratified splitting, JSONL writing, and statistics printing.
"""
from __future__ import annotations

import json
import random
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

from .config import (
    SCRAPED_SOURCES,
    SYNTHETIC_LIKE_SOURCES,
    EVAL_SWAP_SOURCES,
)
from .annotation import auto_annotate, prune_scraped_type_attr

# ── Text cleaning (mirrors app/ner/text_cleaning.py) ──

_CLEAN_DIACRITICS = re.compile(
    "[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC"
    "\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]"
)
_CLEAN_ALEF = str.maketrans({
    "\u0622": "\u0627", "\u0623": "\u0627", "\u0625": "\u0627",
})
_CLEAN_INVISIBLE = re.compile(
    "[\u200B-\u200F\u202A-\u202E\u2060-\u2069\uFEFF\u00AD]"
)
_CLEAN_SPACE = re.compile(r"[ \t]+")
_CLEAN_PUNCT = str.maketrans({
    "\u060C": ",", "\u061B": ";", "\u066B": ".", "\u066C": ",",
    "\u2018": "'", "\u2019": "'", "\u201C": '"', "\u201D": '"',
    "\u2013": "-", "\u2014": "-",
})


def _clean_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = _CLEAN_INVISIBLE.sub("", text)
    text = _CLEAN_DIACRITICS.sub("", text)
    text = text.translate(_CLEAN_ALEF)
    text = text.translate(_CLEAN_PUNCT)
    text = _CLEAN_SPACE.sub(" ", text)
    return text.strip()


def deduplicate(examples: list[dict]) -> list[dict]:
    seen: set[str] = set()
    unique = []
    for ex in examples:
        key = ex["text"].strip()
        if key not in seen:
            seen.add(key)
            unique.append(ex)
    return unique


def enrich_examples_second_pass(
    examples: list[dict], patterns: list[tuple[str, str]],
) -> int:
    """
    Re-run auto_annotate on each example and merge in non-overlapping spans.
    Skips negatives (entities must stay empty).
    """
    added = 0
    for ex in examples:
        if ex.get("source") == "negative":
            continue
        text = ex.get("text") or ""
        if not text.strip():
            continue
        existing = list(ex.get("entities") or [])
        spans = [(e["start"], e["end"]) for e in existing]

        def overlaps(s: int, e: int) -> bool:
            for os_, oe in spans:
                if not (e <= os_ or s >= oe):
                    return True
            return False

        for fe in auto_annotate(text, patterns):
            s, e = fe["start"], fe["end"]
            if overlaps(s, e):
                continue
            existing.append(
                {"start": s, "end": e, "label": fe["label"], "word": fe["word"]},
            )
            spans.append((s, e))
            added += 1

        existing.sort(key=lambda x: x["start"])
        ex["entities"] = existing
        if ex.get("source") in SCRAPED_SOURCES:
            ex["entities"] = prune_scraped_type_attr(ex["entities"], text)
    return added


def write_jsonl(path: Path, examples: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for ex in examples:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")


def clean_corpus(examples: list[dict]) -> list[dict]:
    """Normalize text and re-align entity offsets for the full corpus.

    Applied before validation so that training data matches the inference
    pipeline's ``clean_text()`` preprocessing.
    Uses offset-aware search to avoid the first-match bug when the same
    surface form appears multiple times in one sentence.
    """
    out: list[dict] = []
    fixed = 0
    for ex in examples:
        raw = ex["text"]
        cleaned = _clean_text(raw)
        if cleaned == raw:
            out.append(ex)
            continue
        sorted_ents = sorted(ex.get("entities") or [], key=lambda e: e["start"])
        new_ents: list[dict] = []
        search_from = 0
        for ent in sorted_ents:
            cw = _clean_text(ent["word"])
            if not cw:
                continue
            idx = cleaned.find(cw, search_from)
            if idx < 0:
                idx = cleaned.find(cw)
            if idx >= 0:
                new_ents.append({
                    **ent, "start": idx, "end": idx + len(cw), "word": cw,
                })
                search_from = idx + len(cw)
        out.append({**ex, "text": cleaned, "entities": new_ents})
        fixed += 1
    if fixed:
        print(f"  Cleaned {fixed} examples (Arabic normalization, whitespace, punctuation)")
    return out


def validate(examples: list[dict]) -> list[dict]:
    """Drop examples with broken entity spans or overlapping entities."""
    clean: list[dict] = []
    dropped = 0
    for ex in examples:
        text = ex["text"]
        ok = True
        seen_spans: list[tuple[int, int]] = []
        for ent in ex.get("entities", []):
            s, e = ent["start"], ent["end"]
            if s < 0 or e > len(text) or s >= e:
                ok = False
                break
            span = text[s:e]
            if span != ent["word"]:
                ok = False
                break
            for ps, pe in seen_spans:
                if not (e <= ps or s >= pe):
                    ok = False
                    break
            if not ok:
                break
            seen_spans.append((s, e))
        if ok:
            clean.append(ex)
        else:
            dropped += 1
    if dropped:
        print(f"  Dropped {dropped} examples with broken/overlapping spans")
    return clean


def stratified_split(examples: list[dict],
                     dev_ratio: float = 0.1, test_ratio: float = 0.1):
    """Split examples into train/dev/test, stratified by (lang, source)."""
    by_key: dict[tuple, list[dict]] = defaultdict(list)
    for ex in examples:
        key = (ex.get("lang", "?"), ex.get("source", "?"))
        by_key[key].append(ex)

    train, dev, test = [], [], []
    for key, group in by_key.items():
        random.shuffle(group)
        n = len(group)
        n_dev = max(1, int(n * dev_ratio)) if n >= 3 else 0
        n_test = max(1, int(n * test_ratio)) if n >= 3 else 0
        if n_dev + n_test >= n:
            train.extend(group)
            continue
        test.extend(group[:n_test])
        dev.extend(group[n_test:n_test + n_dev])
        train.extend(group[n_test + n_dev:])

    random.shuffle(train)
    random.shuffle(dev)
    random.shuffle(test)
    return train, dev, test


def remove_train_eval_text_leaks(
    train: list[dict],
    dev: list[dict],
    test: list[dict],
) -> list[dict]:
    """
    Drop train rows whose full ``text`` (stripped) exactly matches a dev or test row.

    Prevents optimistic metrics from duplicated sentences after stratified_split /
    rebalance swaps (train∩dev / train∩test should be 0).
    """
    eval_texts = {ex["text"].strip() for ex in dev} | {ex["text"].strip() for ex in test}
    before = len(train)
    out = [ex for ex in train if ex["text"].strip() not in eval_texts]
    dropped = before - len(out)
    if dropped:
        print(
            f"  Removed {dropped} train examples whose text duplicates dev or test "
            f"(exact match after strip)",
        )
    return out


def _labels_in_example(ex: dict) -> set[str]:
    return {e["label"] for e in ex.get("entities") or []}


def _real_mention_counts(rows: list[dict]) -> dict[str, int]:
    """Entity mention counts from non-synthetic-like sources only."""
    c: dict[str, int] = defaultdict(int)
    for ex in rows:
        if ex.get("source") in SYNTHETIC_LIKE_SOURCES:
            continue
        for e in ex.get("entities") or []:
            c[e["label"]] += 1
    return dict(c)


def _find_swap_out_index(rows: list[dict], rng: random.Random) -> int | None:
    """Index of a row that can be removed from dev/test to free a slot."""
    idxs = [
        i for i, ex in enumerate(rows)
        if ex.get("source") in EVAL_SWAP_SOURCES
    ]
    if not idxs:
        return None
    return rng.choice(idxs)


def _find_train_in_index(
    rows: list[dict], label: str, rng: random.Random,
) -> int | None:
    """Index of a real (non-synthetic-like) row in train that mentions ``label``."""
    idxs = [
        i for i, ex in enumerate(rows)
        if ex.get("source") not in SYNTHETIC_LIKE_SOURCES
        and label in _labels_in_example(ex)
    ]
    if not idxs:
        return None
    return rng.choice(idxs)


def rebalance_splits_for_real_eval(
    train: list[dict],
    dev: list[dict],
    test: list[dict],
    *,
    min_real_dev: dict[str, int] | None = None,
    min_real_test: dict[str, int] | None = None,
    rng: random.Random | None = None,
) -> tuple[list[dict], list[dict], list[dict]]:
    """
    Swap synthetic-like rows out of dev/test for real rows from train so that
    dev and test each have enough entity mentions from scraped/real sources
    for reliable per-label metrics (especially ATTR / PERIOD).

    Preserves split sizes. Does not move ``negative`` examples out of dev/test.
    """
    rng = rng or random.Random()
    if min_real_dev is None:
        min_real_dev = {
            "ATTR": 40, "PERIOD": 40, "SITE": 100, "TYPE": 150, "WILAYA": 150,
        }
    if min_real_test is None:
        min_real_test = {
            "ATTR": 40, "PERIOD": 40, "SITE": 100, "TYPE": 150, "WILAYA": 150,
        }

    def raise_quota(
        split_train: list[dict],
        split_eval: list[dict],
        mins: dict[str, int],
    ) -> int:
        swaps = 0
        priority = ("ATTR", "PERIOD", "SITE", "TYPE", "WILAYA")
        for _ in range(800):
            counts = _real_mention_counts(split_eval)
            progressed = False
            for label in priority:
                if counts.get(label, 0) >= mins.get(label, 0):
                    continue
                ti = _find_train_in_index(split_train, label, rng)
                oi = _find_swap_out_index(split_eval, rng)
                if ti is None or oi is None:
                    continue
                split_train[ti], split_eval[oi] = split_eval[oi], split_train[ti]
                swaps += 1
                progressed = True
                break
            if not progressed:
                break
        return swaps

    sd = raise_quota(train, dev, min_real_dev)
    st = raise_quota(train, test, min_real_test)
    if sd or st:
        print(
            f"  Real-eval rebalance: {sd} train<->dev swaps, "
            f"{st} train<->test swaps (real mention floors in dev/test)",
        )
        rc_dev = _real_mention_counts(dev)
        rc_test = _real_mention_counts(test)
        print(f"    real mentions dev:  {rc_dev}")
        print(f"    real mentions test: {rc_test}")
    return train, dev, test


def print_dataset_stats(examples: list[dict], label: str = "Dataset"):
    """Print a summary table of dataset composition."""
    by_lang: dict[str, int] = defaultdict(int)
    by_source: dict[str, int] = defaultdict(int)
    by_pair: dict[tuple, int] = defaultdict(int)
    for ex in examples:
        lang = ex.get("lang", "?")
        source = ex.get("source", "?")
        by_lang[lang] += 1
        by_source[source] += 1
        by_pair[(lang, source)] += 1

    print(f"\n{label} ({len(examples)} examples):")
    print(f"  By language: { {k: v for k, v in sorted(by_lang.items())} }")
    print(f"  By source:   { {k: v for k, v in sorted(by_source.items())} }")
    if examples and any("sentiment" in ex for ex in examples):
        by_sent: dict[str, int] = defaultdict(int)
        for ex in examples:
            by_sent[str(ex.get("sentiment", "inconnu"))] += 1
        print(f"  By sentiment: { {k: v for k, v in sorted(by_sent.items())} }")
