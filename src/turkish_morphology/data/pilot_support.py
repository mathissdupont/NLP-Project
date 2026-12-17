"""Count feasible small pilot partitions without assigning any examples."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from math import comb
from pathlib import Path

from ..experiments import sha256
from .handoff import check_matched_bundles, label_inventory
from .validation import load_jsonl, validate_records


def _inventory(records, dev, test):
    report = validate_records(records)
    if not report.valid:
        raise ValueError("\n".join(report.errors))
    if any(row["split"] != "unassigned" for row in records):
        raise ValueError("Expected an unassigned pilot inventory")
    if any("rejected" in (r["validation_status"], r["screening_status"]) for r in records):
        raise ValueError("Remove rejected forms and their paired bundles before counting")
    if dev < 1 or test < 1 or dev + test >= report.pairs:
        raise ValueError("Each of train, dev and test needs at least one pair")
    total = comb(report.pairs, dev) * comb(report.pairs - dev, test)
    if total > 100_000:
        raise ValueError("Too many partitions for this exhaustive pilot check")
    check_matched_bundles(records)
    if report.roots != 2 * report.pairs:
        raise ValueError("Expected one real and one nonce root in every pair")
    # Matched bundles guarantee identical per-pair target support on the nonce side.
    # Count the real side once. Nonce rows are never training support.
    labels = label_inventory()
    required = {(t, v) for t in labels for v in labels[t]}
    by_pair = defaultdict(set)
    for row in records:
        if row["root_type"] == "real":
            by_pair[row["pair_id"]].update((t, v) for t, v in row["features"].items()
                                           if v is not None)
    return by_pair, required, total


def _partitions(by_pair, required, dev, test):
    pairs = sorted(by_pair)
    for dev_ids in combinations(pairs, dev):
        rest = sorted(set(pairs).difference(dev_ids))
        for test_ids in combinations(rest, test):
            parts = {"train": sorted(set(rest).difference(test_ids)),
                     "dev": list(dev_ids), "test": list(test_ids)}
            missing = {part: required.difference(*(by_pair[p] for p in ids))
                       for part, ids in parts.items()}
            yield parts, missing


def count_partitions(records: list[dict], dev: int, test: int) -> dict:
    """Require every target value on all three sides. Count families, not tokens."""
    by_pair, required, total = _inventory(records, dev, test)
    labels = label_inventory()
    missing = {part: Counter() for part in ("train", "dev", "test")}
    complete = 0
    for parts, unsupported in _partitions(by_pair, required, dev, test):
        for part in parts:
            missing[part].update(unsupported[part])
        complete += int(not any(unsupported.values()))
    return {
        "scope": "pilot feasibility only, no assignment or release",
        "pair_counts": {"train": len(by_pair) - dev - test, "dev": dev, "test": test},
        "allocations": total, "complete": complete, "incomplete": total - complete,
        "support": [
            {"target": t, "label": v, "families": sum((t, v) in s for s in by_pair.values()),
             "missing_in": {part: counts[t, v] for part, counts in missing.items()}}
            for t in labels for v in labels[t]
        ],
    }


def eligible_partitions(records, dev, test):
    """Keep label coverage and require all evaluated bundles to occur in training."""
    by_pair, required, _ = _inventory(records, dev, test)
    bundles = defaultdict(set)
    for row in records:
        if row["root_type"] == "real":
            bundles[row["pair_id"]].add(tuple(sorted(row["features"].items())))
    all_bundles = set().union(*bundles.values())
    for parts, missing in _partitions(by_pair, required, dev, test):
        if not any(missing.values()) and not all_bundles.difference(
                *(bundles[p] for p in parts["train"])):
            yield parts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--dev-pairs", type=int, required=True)
    parser.add_argument("--test-pairs", type=int, required=True)
    args = parser.parse_args()
    before = sha256(args.dataset)
    results = count_partitions(load_jsonl(args.dataset), args.dev_pairs, args.test_pairs)
    if sha256(args.dataset) != before:
        parser.error("Input changed during the check")
    print(json.dumps({"dataset_sha256": before, **results}, indent=2))
