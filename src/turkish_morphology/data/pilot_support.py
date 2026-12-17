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


def count_partitions(records: list[dict], dev: int, test: int) -> dict:
    """Require every target value on all three sides. Count families, not tokens."""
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
    pairs = sorted(by_pair)
    missing = {part: Counter() for part in ("train", "dev", "test")}
    complete = 0
    for dev_ids in combinations(pairs, dev):
        rest = set(pairs).difference(dev_ids)
        for test_ids in combinations(sorted(rest), test):
            train_ids = rest.difference(test_ids)
            valid = True
            for part, ids in (("train", train_ids), ("dev", dev_ids), ("test", test_ids)):
                unsupported = required.difference(*(by_pair[p] for p in ids))
                if unsupported:
                    valid = False
                    missing[part].update(unsupported)
            complete += int(valid)
    return {
        "scope": "pilot feasibility only, no assignment or release",
        "pair_counts": {"train": len(pairs) - dev - test, "dev": dev, "test": test},
        "allocations": total, "complete": complete, "incomplete": total - complete,
        "support": [
            {"target": t, "label": v, "families": sum((t, v) in s for s in by_pair.values()),
             "missing_in": {part: counts[t, v] for part, counts in missing.items()}}
            for t in labels for v in labels[t]
        ],
    }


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
