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

SLOTS = ("A", "B", "C")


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


def review_evidence(pilot: Path, corpus: Path):
    """Project verified logs onto per-pair evidence, without the analysis key."""
    pairs = {}
    by_token = {}
    for item in load_jsonl(pilot / "inventory.jsonl"):
        pairs[item["pair_id"]] = pair = {
            "lemma": item["lemma"], "nonce": item["nonce"],
            "sentence": item["sentence_id"], "token": item["token_id"],
            "attempts": [], "excluded": {}, "checks": {},
        }
        by_token[pair["sentence"], pair["token"]] = pair

    sentence = None
    for line in corpus.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("# sent_id = "):
            sentence = line.split(" = ", 1)[1]
        fields = line.split("\t")
        if len(fields) == 10 and fields[0].isdigit():
            pair = by_token.get((sentence, int(fields[0])))
            if pair:
                if fields[2] != pair["lemma"] or fields[3] != "NOUN":
                    raise ValueError("Source noun mismatch")
                pair["form"] = fields[1]
    if any("form" not in pair for pair in pairs.values()):
        raise ValueError("Missing source token")
    for row in load_jsonl(pilot / "attempts.jsonl"):
        pairs[row["pair_id"]]["attempts"].append({
            k: row[k] for k in ("attempt", "nonce", "rejection", "hits")
        })
    for row in load_jsonl(pilot / "exclusions.jsonl"):
        group = pairs[row["pair_id"]]["excluded"].setdefault(row["reason"], [])
        label = " / ".join(row["surfaces"][k] for k in ("real", "nonce"))
        if label not in group:
            group.append(label)
    for row in load_jsonl(pilot / "screening.jsonl"):
        checks = pairs[row["pair_id"]]["checks"]
        check = checks.setdefault(row["example_id"] or "root", {"query": row["query"]})
        check[row["source_id"]] = row["hits"]
    return pairs


def make_forms(records, digest, output, reviewers=2, *, evidence=None):
    """Write one portable blank form per independent reviewer."""
    if reviewers not in (2, 3):
        raise ValueError("Expected two or three reviewers")
    page = files("turkish_morphology").joinpath("resources/review.html").read_text(encoding="utf-8")
    def embedded(value):
        return json.dumps(value, ensure_ascii=False).replace("<", r"\u003c")

    data = embedded(review_template(records))
    page = page.replace("__EVIDENCE__", embedded(evidence or {}))
    output.mkdir(parents=True, exist_ok=False)
    for slot in SLOTS[:reviewers]:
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
        if entry.get("slot") not in SLOTS or (slot and slot != entry["slot"]):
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


def compare(records, digest, *logs):
    if len(logs) not in (2, 3):
        raise ValueError("Supply two or three review logs")
    by_id = {r["id"]: r for r in records}
    parsed = [_log(entries, by_id, digest) for entries in logs]
    reviewers = [name for name, _, _ in parsed]
    names = [name.casefold() for name in reviewers if name]
    slots = [slot for _, slot, _ in parsed if slot]
    if len(set(names)) != len(names):
        raise ValueError("Expected distinct reviewers")
    if len(set(slots)) != len(slots):
        raise ValueError("Expected independent forms")
    ballots = [votes for _, _, votes in parsed]
    outcomes = {}
    paired_votes = same_vote = same_analysis = 0
    for key, row in by_id.items():
        if any(key not in votes for votes in ballots):
            outcomes[key] = "missing"
            continue
        paired_votes += 1
        fields = ("segments", "morphemes", "features")
        first = ballots[0][key]
        equal = all(votes[key][f] == first[f] for votes in ballots[1:] for f in fields)
        same_analysis += int(equal and bool(first["segments"]))
        decisions = {votes[key]["decision"] for votes in ballots}
        same_vote += int(len(decisions) == 1)
        if len(decisions) != 1:
            outcomes[key] = "disagreement"
        elif "unsure" in decisions:
            outcomes[key] = "unsure"
        elif "reject" in decisions:
            outcomes[key] = "reject"
        elif not equal or any(first[f] != row[f] for f in fields):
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
        "reviewers": reviewers, "entries": [len(votes) for votes in ballots],
        "paired_votes": paired_votes, "same_vote": same_vote, "same_analysis": same_analysis,
        "counts": dict(Counter(outcomes.values())), "pending": pending,
        "excluded_ids": excluded, "outcomes": outcomes,
    }
