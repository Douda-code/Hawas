"""
Data augmentation: typo injection and Arabizi variant generation.
"""
from __future__ import annotations

import random

from .templates import make_id

_ARABIZI_SWAP_PAIRS = [
    ("7", "h"), ("3", "a"), ("9", "q"), ("5", "kh"),
]


def _inject_typo(text: str, entities: list[dict], rate: float = 0.05) -> tuple[str, list[dict]] | None:
    """Insert random character-level noise outside entity spans, preserving offsets."""
    entity_ranges = set()
    for e in entities:
        entity_ranges.update(range(e["start"], e["end"]))

    chars = list(text)
    new_chars: list[str] = []
    offset_shift = 0
    shifts: list[int] = []

    for i, ch in enumerate(chars):
        shifts.append(offset_shift)
        if i in entity_ranges or not ch.isalpha():
            new_chars.append(ch)
            continue
        if random.random() < rate:
            action = random.choice(["swap", "drop", "double"])
            if action == "swap" and i + 1 < len(chars) and (i + 1) not in entity_ranges:
                new_chars.append(chars[i + 1] if i + 1 < len(chars) else ch)
                new_chars.append(ch)
                shifts.append(offset_shift)
                offset_shift += 1
                continue
            elif action == "drop":
                offset_shift -= 1
                continue
            elif action == "double":
                new_chars.append(ch)
                new_chars.append(ch)
                offset_shift += 1
                continue
        new_chars.append(ch)

    new_text = "".join(new_chars)
    if new_text == text:
        return None

    new_ents = []
    for e in entities:
        s_shift = shifts[e["start"]] if e["start"] < len(shifts) else 0
        e_shift = shifts[e["end"] - 1] if e["end"] - 1 < len(shifts) else s_shift
        ns = e["start"] + s_shift
        ne = e["end"] + e_shift + (1 if e_shift == s_shift else 0)
        ne = min(ne, e["end"] + e_shift + 1)
        word = new_text[ns:ns + len(e["word"])]
        if word == e["word"]:
            new_ents.append({**e, "start": ns, "end": ns + len(e["word"])})

    if not new_ents:
        return None
    return new_text, new_ents


def _arabizi_variant(text: str, entities: list[dict]) -> tuple[str, list[dict]] | None:
    """Swap Arabizi numerals with letter equivalents or vice-versa outside entities."""
    entity_ranges = set()
    for e in entities:
        entity_ranges.update(range(e["start"], e["end"]))

    old_char, new_char = random.choice(_ARABIZI_SWAP_PAIRS)
    direction = random.choice(["to_num", "to_letter"])
    if direction == "to_num":
        old_char, new_char = new_char, old_char

    if old_char not in text:
        return None

    chars = list(text)
    changed = False
    for i, ch in enumerate(chars):
        if i in entity_ranges:
            continue
        if ch == old_char and random.random() < 0.6:
            chars[i] = new_char
            changed = True

    if not changed:
        return None

    new_text = "".join(chars)
    if len(new_text) != len(text):
        return None
    return new_text, entities


def augment_examples(examples: list[dict], fraction: float = 0.2) -> list[dict]:
    """Produce augmented variants for a fraction of the dataset."""
    augmented: list[dict] = []
    candidates = [ex for ex in examples
                  if ex.get("source") == "synthetic" and ex.get("entities")]

    n_to_augment = int(len(candidates) * fraction)
    chosen = random.sample(candidates, min(n_to_augment, len(candidates)))

    for ex in chosen:
        lang = ex.get("lang", "")
        result = None

        if lang == "dz_lat":
            if random.random() < 0.5:
                result = _arabizi_variant(ex["text"], ex["entities"])
            else:
                result = _inject_typo(ex["text"], ex["entities"])
        elif lang in ("dz_codesw", "dz_ar"):
            result = _inject_typo(ex["text"], ex["entities"])
        elif lang == "fr":
            result = _inject_typo(ex["text"], ex["entities"], rate=0.03)

        if result:
            new_text, new_ents = result
            augmented.append({
                "id": make_id(new_text, "aug"),
                "text": new_text,
                "entities": new_ents,
                "lang": lang,
                "source": "augmented",
            })

    return augmented
