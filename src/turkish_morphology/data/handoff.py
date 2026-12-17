"""Ordered pilot inputs for extraction, baselines and probes. No model code."""

from collections import defaultdict
from importlib.resources import files
import json
import math

from .validation import probe_training_records

BASELINES = ("majority", "char_ngram")


def label_inventory() -> dict[str, list[str]]:
    """Follow schema order even when a class is absent from the current split."""
    path = files("turkish_morphology").joinpath("resources/nominal_record.schema.json")
    schema = json.loads(path.read_text(encoding="utf-8"))
    fields = schema["properties"]["features"]["properties"]
    return {key: [v for v in field["enum"] if v is not None] for key, field in fields.items()}


def _pair_bundle(row: dict) -> tuple:
    return row["pair_id"], tuple(sorted(row["features"].items()))


def check_matched_bundles(records: list[dict]) -> None:
    """Check both sides before dropping the nonce members of training pairs."""
    matched = defaultdict(set)
    for row in records:
        key = _pair_bundle(row)
        if row["root_type"] in matched[key]:
            raise ValueError(f"{row['id']}: duplicate analysis for the same pair and root type")
        matched[key].add(row["root_type"])
    for (pair_id, bundle), sides in matched.items():
        if sides != {"real", "nonce"}:
            raise ValueError(f"{pair_id}: unmatched real/nonce bundle {dict(bundle)}")


def check_ordered_ids(expected: list[str], observed: list[str]) -> None:
    """Check one cache layer or one prediction group against its manifest IDs."""
    if any(not isinstance(i, str) or not i for i in observed):
        raise ValueError("Expected nonempty example IDs")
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


def apply_exclusions(handoff: dict, records: list[dict], reasons: dict[str, str]) -> dict:
    """Derive a common mask from alignment failures, keeping the original lists intact."""
    if "exclusions" in handoff:
        raise ValueError("Apply the union of failures once to the original handoff")
    by_id = {r["id"]: r for r in records}
    eligible = handoff["cache_ids"]
    if not reasons.keys() <= set(eligible):
        raise ValueError("Exclusions must refer to eligible cache IDs")
    if any(not isinstance(v, str) or not v.strip() for v in reasons.values()):
        raise ValueError("Each exclusion needs a reason")
    failed = {_pair_bundle(by_id[i]) for i in reasons}
    excluded = {
        i: reasons.get(i, "paired alignment failure")
        for i in eligible if _pair_bundle(by_id[i]) in failed
    }

    def retain(ids):
        return [i for i in ids if i not in excluded]

    tasks = {}
    for name, task in handoff["tasks"].items():
        groups = {key: retain(ids) for key, ids in task["ids"].items()}
        tasks[name] = {"labels": task["labels"].copy(), "ids": groups}
    return {"version": handoff["version"], "cache_ids": retain(eligible),
            "tasks": tasks, "exclusions": excluded}


def check_layer(handoff: dict, example_ids: list[str], matrix, *, hidden_size: int) -> None:
    """Validate one pooled CPU array through the buffer protocol, without ML imports."""
    check_ordered_ids(handoff["cache_ids"], example_ids)
    if not example_ids:
        raise ValueError("No examples remain for extraction")
    view = memoryview(matrix)
    expected = (len(example_ids), hidden_size)
    if type(hidden_size) is not int or hidden_size <= 0 or view.shape != expected:
        raise ValueError(f"Expected layer shape {expected}, got {view.shape}")
    if view.format != "f" or view.itemsize != 4:
        raise ValueError("Layer must have native float32 dtype")
    if not view.c_contiguous:
        view = memoryview(view.tobytes())
    if not all(map(math.isfinite, view.cast("B").cast("f"))):
        raise ValueError("Layer contains non-finite values")


def check_prediction_group(
    handoff: dict, records: list[dict], predictions: list[dict], *,
    feature: str, group: str, run_id: str, model: str, layer: int | None, seed: int,
) -> None:
    """Validate one complete ordered dev/test group against the prepared inputs."""
    if group not in ("dev_real", "dev_nonce", "test_real", "test_nonce"):
        raise ValueError("Expected a dev or test group")
    if not all(isinstance(name, str) and name.strip() for name in (run_id, model)):
        raise ValueError("Expected a run ID and model name")
    if type(seed) is not int or seed < 0:
        raise ValueError("Expected a nonnegative integer seed")
    if layer is not None and (type(layer) is not int or layer < 0):
        raise ValueError("Expected a nonnegative layer index or null for a baseline")
    if (model in BASELINES) != (layer is None):
        raise ValueError("Use a null layer only for majority and char_ngram baselines")
    if feature not in handoff["tasks"]:
        raise ValueError(f"Unknown target {feature}")
    task = handoff["tasks"][feature]
    check_ordered_ids(task["ids"][group], [p.get("example_id") for p in predictions])
    by_id = {r["id"]: r for r in records}
    split, root_type = group.split("_")
    for prediction in predictions:
        example_id = prediction["example_id"]
        row = by_id[example_id]
        gold = row["features"][feature]
        if (row["split"], row["root_type"]) != (split, root_type) or gold not in task["labels"]:
            raise ValueError(f"{example_id}: ineligible example for {group}/{feature}")
        expected = {
            "run_id": run_id, "model": model, "layer": layer, "seed": seed,
            "feature": feature, "condition": "root_generalization",
            "pair_id": row["pair_id"], "split": split, "root_type": root_type, "gold": gold,
        }
        for key, value in expected.items():
            if (key not in prediction or type(prediction[key]) is not type(value)
                    or prediction[key] != value):
                raise ValueError(f"{example_id}: missing or inconsistent {key}")
        if prediction.get("prediction") not in task["labels"]:
            raise ValueError(f"{example_id}: prediction outside the label inventory")
