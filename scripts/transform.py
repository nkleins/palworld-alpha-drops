#!/usr/bin/env python3
"""
Transform DT_PalDropItem(_Common).json so that Alpha (BOSS_) pals drop their
normal counterpart's loot again, in ADDITION to their special parts.

Vanilla puts the normal items into each BOSS_ row but with Rate 0 (and often
omits the rarer normal items entirely). This script, for every BOSS_<X> row
that has a normal <X> counterpart:

  * for each real drop of the normal row (ItemId set and Rate > 0):
      - if that item already exists in the BOSS_ row  -> set its Rate/min/Max
        to the normal values (this "un-zeroes" it),
      - else drop it into the first free (None) slot   -> adds the missing item,
      - else (all 10 slots used)                       -> log an overflow and skip.
  * special part slots (PalCrystal_Ex, PalItem_ToSell_*, ...) are never touched.

Only existing property VALUES are changed; the row structure stays byte-for-byte
compatible, so repacking is safe. All item names copied already exist elsewhere
in the same table, so the NameMap needs no new entries.

Usage:
    python transform.py <input.json> <output.json>
"""
import argparse
import json
from collections import Counter

BOSS_PREFIX = "BOSS_"
SLOTS = range(1, 11)  # ItemId1 .. ItemId10


def get_rows(data):
    return data["Exports"][0]["Table"]["Data"]


def prop_index(row):
    """name -> property object (so we can mutate ['Value'] in place)."""
    return {p["Name"]: p for p in row["Value"]}


def is_empty(item):
    return item in (None, "None", "")


def normal_drops(idx):
    """List of (item, rate, min, max) for real drops (ItemId set, Rate > 0)."""
    drops = []
    for i in SLOTS:
        item = idx[f"ItemId{i}"]["Value"]
        rate = idx[f"Rate{i}"]["Value"]
        if not is_empty(item) and rate not in (None, 0, 0.0):
            drops.append((item, rate,
                          idx[f"min{i}"]["Value"], idx[f"Max{i}"]["Value"]))
    return drops


def set_slot(idx, i, item, rate, mn, mx):
    idx[f"ItemId{i}"]["Value"] = item
    idx[f"Rate{i}"]["Value"] = rate
    idx[f"min{i}"]["Value"] = mn
    idx[f"Max{i}"]["Value"] = mx


def transform(data):
    rows = get_rows(data)
    by = {r["Name"]: r for r in rows}
    stats = Counter()
    skipped, overflow = [], []

    for name, row in by.items():
        if not name.startswith(BOSS_PREFIX):
            continue
        stats["boss_rows"] += 1
        normal = by.get(name[len(BOSS_PREFIX):])
        if normal is None:
            stats["skipped_no_counterpart"] += 1
            skipped.append(name)
            continue

        stats["patched_rows"] += 1
        bidx = prop_index(row)
        drops = normal_drops(prop_index(normal))

        def slot_with(item):
            for i in SLOTS:
                if bidx[f"ItemId{i}"]["Value"] == item:
                    return i
            return None

        def free_slot():
            for i in SLOTS:
                if is_empty(bidx[f"ItemId{i}"]["Value"]):
                    return i
            return None

        for item, rate, mn, mx in drops:
            i = slot_with(item)
            if i is not None:
                set_slot(bidx, i, item, rate, mn, mx)
                stats["items_set"] += 1
            elif (i := free_slot()) is not None:
                set_slot(bidx, i, item, rate, mn, mx)
                stats["items_added"] += 1
            else:
                overflow.append((name, item))
                stats["items_overflow"] += 1

    return stats, skipped, overflow


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    args = ap.parse_args()

    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)

    stats, skipped, overflow = transform(data)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"== {args.input} ==")
    for k in ("boss_rows", "patched_rows", "skipped_no_counterpart",
              "items_set", "items_added", "items_overflow"):
        print(f"   {k:<24} {stats[k]}")
    if skipped:
        print(f"   uebersprungen (kein Normal-Gegenstueck): {len(skipped)}")
    if overflow:
        print(f"   overflow (kein Slot frei): {len(overflow)}")
        for n, it in overflow[:20]:
            print(f"       {n}: {it}")


if __name__ == "__main__":
    main()
