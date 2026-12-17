"""Independent pilot reviews. Never infer human votes from generated analyses."""

from collections import Counter
from datetime import datetime, timedelta
from importlib.resources import files
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..experiments import sha256
from .pilot import build, review_template
from .validation import load_jsonl


def verify_candidates(directory: Path, raw: Path, config: Path, registry: Path):
    """Replay generation and every source query, including rejected attempts."""
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    with TemporaryDirectory() as tmp:
        replay = build(config, registry, raw / "tr_gb-ud-test.conllu",
                       raw / "master-dictionary.dict", Path(tmp) / "replay")
    for key, value in replay.items():
        if key not in ("created_utc", "git") and manifest.get(key) != value:
            raise ValueError(f"Pilot replay mismatch: {key}")
    for name, digest in replay["file_sha256"].items():
        if sha256(directory / name) != digest:
            raise ValueError(f"Changed pilot evidence: {name}")
    return manifest, load_jsonl(directory / "candidates.jsonl")


def make_forms(records, digest, output):
    """Write two portable blank forms. Keep both generated labels and votes out."""
    page = files("turkish_morphology").joinpath("resources/review.html").read_text(encoding="utf-8")
    data = json.dumps(review_template(records), ensure_ascii=False).replace("<", r"\u003c")
    output.mkdir(parents=True, exist_ok=False)
    for slot in ("A", "B"):
        html = page.replace("__SLOT__", slot).replace("__DIGEST__", digest).replace("__ROWS__", data)
        (output / f"review-{slot}.html").write_text(html, encoding="utf-8")


def _log(entries, expected, digest):
    votes = {}
    reviewer = None
    slot = None
    for entry in entries:
        key = entry["example_id"]
        if key not in expected or key in votes:
            raise ValueError(f"Unknown or repeated example: {key}")
        record = expected[key]
        if (entry["pair_id"] != record["pair_id"] or entry["surface"] != record["surface"]
                or entry["evidence_ref"] != "manifest.json"
                or entry.get("candidate_sha256") != digest):
            raise ValueError(f"{key}: review belongs to another record or inventory")
        name = entry["reviewer_id"]
        if not isinstance(name, str) or not name.strip() or name != name.strip():
            raise ValueError(f"{key}: missing or invalid reviewer ID")
        if reviewer is not None and reviewer != name:
            raise ValueError("Mixed reviewers within one log")
        reviewer = name
        if entry.get("slot") not in ("A", "B") or (slot and slot != entry["slot"]):
            raise ValueError("Expected one form slot per review log")
        slot = entry["slot"]
        stamp = entry["timestamp_utc"]
        if not isinstance(stamp, str) or datetime.fromisoformat(stamp).utcoffset() != timedelta(0):
            raise ValueError(f"{key}: expected a UTC timestamp")
        if entry["decision"] not in ("accept", "reject", "unsure"):
            raise ValueError(f"{key}: invalid decision")
        if not isinstance(entry["reason"], str) or not entry["reason"].strip():
            raise ValueError(f"{key}: missing reason")
        if entry["decision"] == "accept" and entry.get("evidence_checked") is not True:
            raise ValueError(f"{key}: source and screening review required")
        votes[key] = entry
    return reviewer, slot, votes


def compare(records, digest, first, second):
    by_id = {r["id"]: r for r in records}
    left, slot_a, a = _log(first, by_id, digest)
    right, slot_b, b = _log(second, by_id, digest)
    if left and right and left.casefold() == right.casefold():
        raise ValueError("Two distinct reviewers required")
    if slot_a and slot_a == slot_b:
        raise ValueError("Expected independent A and B forms")
    outcomes = {}
    paired_votes = same_vote = same_analysis = 0
    for key, row in by_id.items():
        if key not in a or key not in b:
            outcomes[key] = "missing"
            continue
        paired_votes += 1
        fields = ("segments", "morphemes", "features")
        equal = all(a[key][f] == b[key][f] for f in fields)
        same_analysis += int(equal and bool(a[key]["segments"]))
        x, y = a[key]["decision"], b[key]["decision"]
        same_vote += int(x == y)
        if x != y:
            outcomes[key] = "disagreement"
        elif x == "unsure":
            outcomes[key] = "unsure"
        elif x == "reject":
            outcomes[key] = "reject"
        elif not equal or any(a[key][f] != row[f] for f in fields):
            outcomes[key] = "analysis_mismatch"
        else:
            outcomes[key] = "accept"
    # Human rejection excludes the corresponding bundle on both sides.
    def bundle(row):
        return row["pair_id"], tuple(sorted(row["features"].items()))

    rejected = {bundle(r) for r in records if outcomes[r["id"]] == "reject"}
    excluded = [r["id"] for r in records if bundle(r) in rejected]
    pending = {k: v for k, v in outcomes.items() if v not in ("accept", "reject")}
    return {
        "reviewers": [left, right], "entries": [len(a), len(b)],
        "paired_votes": paired_votes, "same_vote": same_vote, "same_analysis": same_analysis,
        "counts": dict(Counter(outcomes.values())), "pending": pending,
        "excluded_ids": excluded, "outcomes": outcomes,
    }
