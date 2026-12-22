"""Cross-check local rows and publish only aggregate, pre-outcome measurements."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from ..data.validation import load_jsonl
from ..experiments import sha256
from .inventory import POOL, SOURCE, panel, prior, read
from .review import material


def summary():
    key, pairs, checks = material()
    manifest = read(POOL / "manifest.json")
    evidence = load_jsonl(POOL / "screening.jsonl")
    attempts = load_jsonl(POOL / "attempts.jsonl")
    rows = load_jsonl(POOL / "candidates.jsonl")
    roots, history = prior()
    sides = defaultdict(set)
    patterns = defaultdict(set)
    ids = {e["id"]: e for e in evidence}
    for row in rows:
        if (row["split"] != "unassigned" or row["validation_status"] != "pending"
                or row["reviewers"] or row["root"] in roots or row["surface"] in history):
            raise ValueError("Review or historical overlap")
        pair = row["pair_id"]
        kind = row["root_type"]
        if row["root"] != pairs[pair]["lemma" if kind == "real" else "nonce"]:
            raise ValueError("Root mismatch")
        sides[pair, kind].add(tuple(row["morphemes"]))
        if kind == "nonce":
            e = ids[row["id"]]
            patterns[e["panel"]].add(tuple(row["morphemes"]))
            if e["pair_id"] != pair or any(e["hits"].values()) or e["nonce_readings"] or not e["real_readings"]:
                raise ValueError("Screening failure")
    n = len(pairs)
    if (sha256(SOURCE) != manifest["registry_sha256"] or checks["scores_produced"]
            or checks["failed_families"] or len(sides) != 2*n or len(rows) != 60*n
            or len({r["surface"] for r in rows}) != len(rows)
            or len({r["id"] for r in rows}) != len(rows)
            or len(evidence) != 30*n or len(ids) != len(evidence)
            or {len(side) for side in sides.values()} != {30}
            or len(set(map(frozenset, sides.values()))) != 1
            or {k: len(v) for k,v in patterns.items()} != Counter(panel().values())
            or len(checks["stats"]) != 6 or any(s["n"] != 30*n for s in checks["stats"])):
        raise ValueError("Candidate panel or alignment mismatch")
    return dict(manifest=manifest, tokenization=checks, review_digest=key,
                multiple_real_readings=sum(e["real_readings"] > 1 for e in evidence),
                nonce_rejections=Counter(e["reason"] for e in attempts if e["reason"]),
                status="Pending human review. No split, scores or release.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    with parser.parse_args().out.open("x", encoding="utf8", newline="\n") as stream:
        print(json.dumps(summary(), indent=2), file=stream)
