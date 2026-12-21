"""D014: replay the private inventory and apply an explicit joint decision."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..experiments import sha256
from .handoff import check_matched_bundles, label_inventory
from .pilot import support
from .register_pool import register
from .validation import load_jsonl, validate_records


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def allocation(rows, previous):
    pairs = {r["pair_id"] for r in rows}
    old = {p: split for split, ids in previous.items() for p in ids}
    if len(old) != 12 or len(pairs) != 36 or not old.keys() <= pairs:
        raise ValueError("Expected the original 12 families plus 24 additions")
    fresh = sorted(pairs - old.keys(), key=lambda p: hashlib.sha256(f"42:{p}".encode()).digest())
    parts = {**old, **{p: "dev" if i < 3 else "test" if i < 6 else "train"
                       for i, p in enumerate(fresh)}}
    real = {s: [r for r in rows if parts[r["pair_id"]] == s and r["root_type"] == "real"]
            for s in ("train", "dev", "test")}
    training = {tuple(r["morphemes"]) for r in real["train"]}
    for split, group in real.items():
        for target, labels in label_inventory().items():
            if {r["features"][target] for r in group} - {None} != set(labels):
                raise ValueError(f"Missing support in {split}/{target}")
        if any(tuple(r["morphemes"]) not in training for r in group):
            raise ValueError("Unknown evaluation bundle")
    return parts


def build(output):
    root = Path("data/processed")
    pool = root / "registered-1632-v1"
    extension = root / "pilot-extension-v1"
    keys = root / "pilot-cozumler-20261220"
    logs = root / "pilot-reviews-20261220"
    previous = Path("data/splits/exploratory-d012/split.json")
    joint = pool / "joint-decision.json"
    decision = read(joint)
    reference = keys / "havuz-1632.jsonl"
    report = read(logs / "comparison.json")
    key = read(keys / "manifest.json")
    if (decision["decision"] != "accept" or decision["scope"] != "expanded-pilot-only"
            or decision["count"] != 1632 or decision["reviewers"] != report["reviewers"]
            or set(decision["stems"]) != {"sahem", "ocotüs"} or not decision["reason"].strip()
            or sha256(reference) != decision["reference_file_sha256"]
            or sha256(previous) != decision["original_split_sha256"]
            or sha256(logs / "comparison.json") != key["original_comparison"]
            or set(key["resolved_reference_ids"]) != set(report["pending"])
            or len(report["pending"]) != 50):
        raise ValueError("Decision, resolved analyses or original inventory mismatch")
    with TemporaryDirectory() as tmp:
        replay = register(root / "pilot-v1-pending", [logs / f"review-{s}.jsonl" for s in "ABC"],
                          extension, Path(tmp) / "registered")
    if replay["pool_sha256"] != sha256(pool / "pool.jsonl") or replay["records"] != 1632:
        raise ValueError("Inventory changed")
    rows = load_jsonl(reference)
    def analyses(values):
        return {r["id"]: {k: v for k, v in r.items() if k != "notes"} for r in values}
    if len(rows) != 1632 or analyses(rows) != analyses(load_jsonl(pool / "pool.jsonl")):
        raise ValueError("Reference labels differ from screened inventory")
    check_matched_bundles(rows)
    parts = allocation(rows, read(previous)["pairs"])
    records = [dict(r, validation_status="accepted", split=parts[r["pair_id"]],
                    reviewers=decision["reviewers"],
                    screening_status="passed" if r["root_type"] == "nonce" else "not_applicable",
                    notes="D014 joint pilot decision. Team IDs denote group review. See split.json.")
               for r in rows]
    sources = Path("data/source_registry.json")
    result = validate_records(records, release=True, sources=read(sources))
    if not result.valid:
        raise ValueError(result.errors[:5])
    output.mkdir(parents=True, exist_ok=False)
    path = output / "dataset.jsonl"
    with path.open("x", encoding="utf-8", newline="\n") as f:
        for row in records:
            print(json.dumps(row, ensure_ascii=False, sort_keys=True), file=f)
    audit = dict(protocol="D014", scope="expanded exploratory pilot only", seed=42,
                 previous_split_sha256=sha256(previous), joint_decision_sha256=sha256(joint),
                 sources_sha256=sha256(sources), dataset_sha256=sha256(path),
                 config_sha256=sha256(Path("configs/expanded.toml")),
                 reference_sha256=sha256(reference), pool_sha256=replay["pool_sha256"],
                 counts=result.split_counts,
                 pairs={s: sorted(p for p in parts if parts[p] == s) for s in result.split_counts},
                 support={s: support([r for r in records if r["split"] == s]) for s in result.split_counts},
                 exclude_from_main_test=read(extension / "manifest.json")["exclude_from_main_test"])
    (output / "split.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(result.split_counts, audit["dataset_sha256"])


if __name__ == "__main__":
    build(Path("data/splits/expanded-d014"))
