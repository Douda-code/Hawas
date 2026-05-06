"""
build_tourism_dataset.py
========================
Generates a comprehensive NER dataset for Algerian tourism.

Sources:
  - Synthetic templates in French, Arabic, English, and Algerian Darija
    (Arabic script + Arabizi + French-Darija code-switching)
  - Wikipedia article scraping (optional, --scrape flag)
  - Wikivoyage travel-guide scraping (optional, --wikivoyage flag)
  - Instagram captions from public tourism accounts (optional, --instagram flag)
  - YouTube video descriptions and comments (optional, --youtube flag, needs YOUTUBE_API_KEY)
  - ELNER-DZ Darija/Arabizi dataset (optional, --elnerdz flag, needs data/elnerdz/data.json)
  - Auto-annotated descriptions from the tourism catalog
  - Data augmentation: typo injection, Arabizi variants (optional, --augment flag)
  - Second annotation pass merges extra auto_annotate spans (non-overlapping);
    negatives are skipped.
  - --max-synthetic-ratio caps synthetic + augmented + synthetic_multi +
    catalog_desc + negative vs scraped sources.

Entity labels: SITE, WILAYA, TYPE, PERIOD, ATTR

Output:
  data/corpus/train.jsonl   (~80%)  — stratified by (lang, source)
  data/corpus/dev.jsonl     (~10%)
  data/corpus/test.jsonl    (~10%)
  data/corpus/dataset.jsonl (complete)

Usage:
  python scripts/build_tourism_dataset.py
  python scripts/build_tourism_dataset.py --scrape --wikivoyage
  python scripts/build_tourism_dataset.py --scrape --wikivoyage --wikivoyage-ar
  python scripts/build_tourism_dataset.py --scrape --instagram
  python scripts/build_tourism_dataset.py --scrape --instagram --augment
  python scripts/build_tourism_dataset.py --scrape --instagram --variants 2
  python scripts/build_tourism_dataset.py --elnerdz
"""
from __future__ import annotations

import argparse
import os
import random
from collections import defaultdict

from dataset.config import CORPUS, SYNTHETIC_LIKE_SOURCES, load_all
from dataset.annotation import build_entity_patterns
from dataset.synthetic import generate_synthetic
from dataset.scrapers import (
    scrape_wikipedia_corpus,
    scrape_wikivoyage_corpus,
    scrape_instagram_corpus,
    scrape_youtube_corpus,
)
from dataset.elnerdz import load_elnerdz_corpus
from dataset.augmentation import augment_examples
from dataset.dataset import (
    deduplicate,
    clean_corpus,
    enrich_examples_second_pass,
    write_jsonl,
    validate,
    stratified_split,
    rebalance_splits_for_real_eval,
    remove_train_eval_text_leaks,
    print_dataset_stats,
)
from dataset.sentiment_enrichment import enrich_examples_with_sentiment


def main():
    parser = argparse.ArgumentParser(description="Build tourism NER dataset")
    parser.add_argument("--scrape", action="store_true",
                        help="Scrape Wikipedia for additional examples")
    parser.add_argument("--wikivoyage", action="store_true",
                        help="Scrape Wikivoyage travel guides (French only by default)")
    parser.add_argument("--wikivoyage-ar", action="store_true",
                        help="Also query ar.wikivoyage (usually sparse; many not found)")
    parser.add_argument("--instagram", action="store_true",
                        help="Scrape Instagram tourism accounts (needs instaloader)")
    parser.add_argument("--youtube", action="store_true",
                        help="Scrape YouTube videos/comments (needs YOUTUBE_API_KEY env var)")
    parser.add_argument("--elnerdz", action="store_true",
                        help="Include ELNER-DZ Darija/Arabizi examples (needs data/elnerdz/data.json)")
    parser.add_argument("--max-elnerdz", type=int, default=5000,
                        help="Max ELNER-DZ examples to include (default 5000)")
    parser.add_argument("--augment", action="store_true",
                        help="Apply data augmentation (typos, Arabizi variants)")
    parser.add_argument("--cache", action="store_true",
                        help="Cache scraped results to data/.scrape_cache/")
    parser.add_argument("--variants", type=int, default=1,
                        help="Number of random variants per template per site")
    parser.add_argument("--max-synthetic-ratio", type=float, default=0.5,
                        help="Cap synthetic-like sources (synthetic, augmented, "
                             "synthetic_multi, catalog_desc, negative) at this "
                             "fraction of the full dataset (default 0.5)")
    parser.add_argument("--max-youtube-ratio", type=float, default=1.0,
                        help="Cap YouTube rows at this fraction of the dataset "
                             "after dedup (1.0 = no cap)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--no-eval-rebalance",
        action="store_true",
        help="Disable dev/test swap that boosts real-source mention counts per label for metrics",
    )
    args = parser.parse_args()

    random.seed(args.seed)

    print("Loading reference data ...")
    catalog, wilayas, lexicon, wilaya_map, type_map, period_map = load_all()
    print(f"  {len(catalog)} sites, {len(wilayas)} wilayas")

    print("Generating synthetic examples ...")
    examples = generate_synthetic(
        catalog, wilaya_map, type_map, period_map, lexicon,
        variants=args.variants,
    )
    print(f"  {len(examples)} synthetic examples")

    if args.scrape:
        print("Scraping Wikipedia ...")
        wiki = scrape_wikipedia_corpus(catalog, wilayas, lexicon,
                                       use_cache=args.cache)
        print(f"  {len(wiki)} Wikipedia examples")
        examples.extend(wiki)

    if args.wikivoyage:
        print("Scraping Wikivoyage ...")
        wv = scrape_wikivoyage_corpus(
            catalog, wilayas, lexicon,
            use_cache=args.cache,
            include_ar=args.wikivoyage_ar,
        )
        print(f"  {len(wv)} Wikivoyage examples")
        examples.extend(wv)

    if args.instagram:
        print("Scraping Instagram ...")
        ig_ex = scrape_instagram_corpus(catalog, wilayas, lexicon)
        print(f"  {len(ig_ex)} Instagram examples")
        examples.extend(ig_ex)

    if args.youtube:
        yt_key = os.environ.get("YOUTUBE_API_KEY", "")
        if not yt_key:
            print("Skipping YouTube — set YOUTUBE_API_KEY environment variable")
        else:
            print("Scraping YouTube ...")
            yt_ex = scrape_youtube_corpus(catalog, wilayas, lexicon,
                                          api_key=yt_key, use_cache=args.cache)
            print(f"  {len(yt_ex)} YouTube examples")
            examples.extend(yt_ex)

    if args.elnerdz:
        print("Loading ELNER-DZ Darija/Arabizi corpus ...")
        eldz = load_elnerdz_corpus(catalog, wilayas, lexicon,
                                   max_examples=args.max_elnerdz)
        print(f"  {len(eldz)} ELNER-DZ examples")
        examples.extend(eldz)

    if args.augment:
        print("Augmenting dataset ...")
        aug = augment_examples(examples)
        print(f"  {len(aug)} augmented examples")
        examples.extend(aug)

    examples = deduplicate(examples)
    print(f"\nTotal after dedup: {len(examples)}")

    if args.max_youtube_ratio < 1.0 and examples:
        yt_rows = [ex for ex in examples if ex.get("source") == "youtube"]
        non_yt = [ex for ex in examples if ex.get("source") != "youtube"]
        cap = int(len(examples) * args.max_youtube_ratio)
        if len(yt_rows) > cap >= 0:
            print(
                f"  Downsampling YouTube "
                f"({len(yt_rows)} -> {cap}) for max ratio {args.max_youtube_ratio:.0%}",
            )
            yt_rows = random.sample(yt_rows, cap)
        examples = non_yt + yt_rows
        random.shuffle(examples)

    negatives = [ex for ex in examples if ex.get("source") == "negative"]
    non_neg = [ex for ex in examples if ex.get("source") != "negative"]
    real_like = [ex for ex in non_neg if ex.get("source") not in SYNTHETIC_LIKE_SOURCES]
    synth_like = [ex for ex in non_neg if ex.get("source") in SYNTHETIC_LIKE_SOURCES]
    if real_like and args.max_synthetic_ratio < 1.0:
        m = args.max_synthetic_ratio
        max_synth = int(len(real_like) * m / (1.0 - m))
        if len(synth_like) > max_synth > 0:
            print(
                f"  Downsampling synthetic-like "
                f"({len(synth_like)} -> {max_synth}) for target ratio {m:.0%}",
            )
            synth_like = random.sample(synth_like, max_synth)
    examples = real_like + synth_like + negatives
    random.shuffle(examples)
    print(f"  Protected {len(negatives)} negative examples from downsampling")

    patterns = build_entity_patterns(catalog, wilayas, lexicon)
    n_added = enrich_examples_second_pass(examples, patterns)
    print(f"  Second-pass annotation: +{n_added} entity spans merged")

    syn_ct = sum(1 for ex in examples if ex.get("source") in SYNTHETIC_LIKE_SOURCES)
    if examples:
        print(
            f"  Synthetic-like ratio: {syn_ct / len(examples):.1%} "
            f"({syn_ct} / {len(examples)})",
        )

    print("Cleaning and normalizing text ...")
    examples = clean_corpus(examples)

    print("Validating spans ...")
    examples = validate(examples)

    print("Attaching document sentiment + SENTIMENT spans ...")
    examples = enrich_examples_with_sentiment(examples)
    examples = validate(examples)

    print_dataset_stats(examples, "Full dataset")

    train, dev, test = stratified_split(examples)
    if not args.no_eval_rebalance:
        rr = random.Random(args.seed + 777)
        train, dev, test = rebalance_splits_for_real_eval(
            train, dev, test, rng=rr,
        )
    train = remove_train_eval_text_leaks(train, dev, test)

    for name, split in [("train", train), ("dev", dev), ("test", test)]:
        langs: dict[str, int] = defaultdict(int)
        for ex in split:
            langs[ex.get("lang", "?")] += 1
        print(f"  {name}: {len(split)} examples — {dict(sorted(langs.items()))}")

    write_jsonl(CORPUS / "dataset.jsonl", examples)
    write_jsonl(CORPUS / "train.jsonl", train)
    write_jsonl(CORPUS / "dev.jsonl", dev)
    write_jsonl(CORPUS / "test.jsonl", test)

    print(f"\nDataset written to {CORPUS}/")
    print(f"  dataset.jsonl  {len(examples)} examples")
    print(f"  train.jsonl    {len(train)}")
    print(f"  dev.jsonl      {len(dev)}")
    print(f"  test.jsonl     {len(test)}")


if __name__ == "__main__":
    main()
