"""
dataset — Algerian tourism NER dataset builder.

Submodules:
  config       Paths, constants, reference-data loading
  templates    Template strings, value generators, fill_template
  annotation   Auto-annotation engine, entity patterns, quality filters
  synthetic    Synthetic example generation (template + hand-crafted)
  scrapers     Web scraping (Wikipedia, Wikivoyage, Instagram, YouTube)
  augmentation Typo injection, Arabizi variant generation
  dataset      Dedup, validate, split, write, stats
"""
