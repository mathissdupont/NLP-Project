"""Ordered pilot inputs for extraction, baselines and probes. No model code."""

from collections import defaultdict
from importlib.resources import files
import json

from .validation import probe_training_records


def label_inventory() -> dict[str, list[str]]:
    """Follow schema order even when a class is absent from the current split."""
    path = files("turkish_morphology").joinpath("resources/nominal_record.schema.json")
    schema = json.loads(path.read_text(encoding="utf-8"))
    fields = schema["properties"]["features"]["properties"]
    return {key: [v for v in field["enum"] if v is not None] for key, field in fields.items()}


def check_matched_bundles(records: list[dict]) -> None:
    """Check both sides before dropping the nonce members of training pairs."""
    matched = defaultdict(set)
    for row in records:
        bundle = tuple(sorted(row["features"].items()))
        key = (row["pair_id"], bundle)
        if row["root_type"] in matched[key]:
            raise ValueError(f"{row['id']}: duplicate analysis for the same pair and root type")
        matched[key].add(row["root_type"])
    for (pair_id, bundle), sides in matched.items():
        if sides != {"real", "nonce"}:
            raise ValueError(f"{pair_id}: unmatched real/nonce bundle {dict(bundle)}")


def check_ordered_ids(expected: list[str], observed: list[str]) -> None:
    """Check one cache layer or one prediction group against its manifest IDs."""
    if len(set(expected)) != len(expected) or len(set(observed)) != len(observed):
        raise ValueError("Duplicate example IDs")
    if len(expected) != len(observed):
        raise ValueError(f"Expected {len(expected)} example IDs, got {len(observed)}")
    for index, (wanted, actual) in enumerate(zip(expected, observed)):
        if wanted != actual:
            raise ValueError(f"ID mismatch at row {index}: expected {wanted}, got {actual}")


def pilot_handoff(records: list[dict], targets: list[str]) -> dict:
    """Called after release validation by prepare_run for the root-generalization pilot."""
    if any(row["validation_status"] != "accepted" or row["split"] == "unassigned"
           for row in records):
        raise ValueError("Pilot handoff requires accepted, partitioned records")
    check_matched_bundles(records)
    labels = label_inventory()
    training = {r["id"] for r in probe_training_records(records)}
    groups = ("fit", "dev_real", "dev_nonce", "test_real", "test_nonce")
    tasks = {t: {"labels": labels[t], "ids": {g: [] for g in groups}} for t in targets}
    cache_ids = []
    for row in records:
        if row["split"] == "train":
            if row["id"] not in training:
                continue
            group = "fit"
        else:
            group = f"{row['split']}_{row['root_type']}"
        cache_ids.append(row["id"])
        for target, task in tasks.items():
            # Release validation enforces null iff the possessor target is inapplicable.
            if row["features"][target] is not None:
                task["ids"][group].append(row["id"])
    return {"version": "0.1.0", "cache_ids": cache_ids, "tasks": tasks}
