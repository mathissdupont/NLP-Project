"""Generate blind review forms, compare human logs and freeze a reviewed pilot."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from ..experiments import git_state, sha256
from .handoff import check_matched_bundles, pilot_handoff
from .pilot import support
from .pilot_support import eligible_partitions
from .review import compare, make_forms, review_evidence, verify_candidates
from .validation import load_jsonl, validate_records


def _write(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as out:
        print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True), file=out)


def _coverage(records):
    observed = {}
    for split in ("train", "dev", "test"):
        group = [r for r in records if r["split"] == split]
        real = [r for r in group if r["root_type"] == "real"]
        variants = Counter((tag, segment) for r in real
                           for tag, segment in zip(r["morphemes"], r["segments"][1:], strict=True))
        observed[split] = {
            "support": support(group), "real_families": len({r["pair_id"] for r in real}),
            "real_allomorphs": [{"morpheme": m, "form": s, "count": count}
                                for (m, s), count in sorted(variants.items())],
            "nonce_role": "audit_only" if split == "train" else "evaluation",
        }
    return observed


def partition(records, report, sources, *, seed, dev, test):
    if report["pending"] or not all(report["reviewers"]):
        raise ValueError("Incomplete reviews or unresolved disagreements")
    keep = [r for r in records if r["id"] not in report["excluded_ids"]]
    if any(report["outcomes"][r["id"]] != "accept" for r in keep):
        raise ValueError("Every retained observation needs unanimous human acceptance")
    if type(seed) is not int or seed < 0:
        raise ValueError("Expected a nonnegative split seed")
    # Stable across Python versions. No evaluation metrics enter the ranking.
    chosen = best = None
    count = 0
    for parts in eligible_partitions(keep, dev, test):
        count += 1
        payload = json.dumps([seed, parts], sort_keys=True, separators=(",", ":")).encode()
        rank = hashlib.sha256(payload).digest()
        if best is None or rank < best:
            best, chosen = rank, parts
    if chosen is None:
        raise ValueError("No allocation covers every label and training bundle requirement")
    split = {p: group for group, pairs in chosen.items() for p in pairs}
    dataset = [
        dict(row, split=split[row["pair_id"]], validation_status="accepted",
             reviewers=report["reviewers"],
             screening_status="passed" if row["root_type"] == "nonce" else "not_applicable",
             notes="Pilot only. See split.json and the linked review and screening evidence.")
        for row in keep
    ]
    check = validate_records(dataset, release=True, sources=sources)
    if not check.valid:
        raise ValueError("\n".join(check.errors))
    handoff = pilot_handoff(dataset, list(dataset[0]["features"]))
    audit = {
        "condition": "root_generalization", "seed": seed, "ranking": "min-sha256-seed-parts-v1",
        "eligible_allocations": count, "pairs": chosen, "held_out_bundles": [],
        "coverage": _coverage(dataset),
        "members": [{k: r[k] for k in ("id", "root_id", "pair_id", "root_type", "split")}
                    for r in dataset],
        "fit_ids": {key: task["ids"]["fit"] for key, task in handoff["tasks"].items()},
    }
    return dataset, audit


def exploratory_subset(records, digest, logs, report):
    """Keep intact, unanimously supported pairs without changing any votes."""
    if len(logs) != 3 or report["paired_votes"] != len(records):
        raise ValueError("Exploration requires three complete independent logs")
    check_matched_bundles(records)

    def bundle(row):
        return row["pair_id"], tuple(sorted(row["features"].items()))

    outcomes = report["outcomes"]
    blocked = {bundle(r) for r in records if outcomes[r["id"]] != "accept"}
    kept = [r for r in records if bundle(r) not in blocked]
    if not kept:
        raise ValueError("No unanimously supported pairs remain")
    check_matched_bundles(kept)
    ids = {r["id"] for r in kept}
    omitted = {i: ("paired exclusion" if status == "accept" else status)
               for i, status in outcomes.items() if i not in ids}
    subset = compare(kept, digest, *([v for v in log if v["example_id"] in ids] for log in logs))
    return kept, subset, omitted


def run(args):
    manifest, records = verify_candidates(args.pilot, args.raw, args.config, args.sources)
    digest = manifest["file_sha256"]["candidates.jsonl"]
    if args.action == "forms":
        evidence = review_evidence(args.pilot, args.raw / "tr_gb-ud-test.conllu")
        make_forms(records, digest, args.output, args.reviewers, evidence=evidence)
        return {"blank_forms": args.reviewers, "examples": len(records), "candidate_sha256": digest}

    hashes = [sha256(path) for path in args.logs]
    logs = [load_jsonl(path) for path in args.logs]
    report = compare(records, digest, *logs)
    if [sha256(path) for path in args.logs] != hashes:
        raise ValueError("Review log changed during verification")
    report.update(candidate_sha256=digest, review_sha256=hashes)
    if args.action == "compare":
        _write(args.output, report)
        return report["counts"]

    if not args.protocol_ref.strip():
        raise ValueError("Expected a reference to the agreed pilot protocol")
    sources = json.loads(args.sources.read_text(encoding="utf-8"))
    exploratory = args.action == "explore"
    selected = report
    if exploratory:
        records, selected, omitted = exploratory_subset(records, digest, logs, report)
    dataset, audit = partition(records, selected, sources, seed=args.seed,
                               dev=args.dev_pairs, test=args.test_pairs)
    if exploratory:
        audit.update(scope="exploratory-consensus-only", omitted=omitted,
                     selected_counts=selected["counts"])
        for row in dataset:
            row["notes"] = "Exploratory consensus subset only. Original votes and omissions in review.json and split.json."
    args.output.mkdir(parents=True, exist_ok=False)
    path = args.output / "dataset.jsonl"
    with path.open("x", encoding="utf-8", newline="\n") as out:
        for row in dataset:
            print(json.dumps(row, ensure_ascii=False, sort_keys=True), file=out)
    _write(args.output / "review.json", report)
    digest = sha256(path)
    audit.update(
        version=f"{manifest['version']}-{digest}", dataset_sha256=digest,
        protocol_ref=args.protocol_ref, code=git_state(Path(__file__).resolve().parent),
        review_sha256=sha256(args.output / "review.json"),
        candidate_manifest_sha256=sha256(args.pilot / "manifest.json"),
        evidence=manifest["file_sha256"], registry_sha256=manifest["registry_sha256"],
        exclude_from_main_test=manifest["exclude_from_main_test"],
    )
    _write(args.output / "split.json", audit)
    return {"examples": len(dataset), "dataset_sha256": digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("forms", "compare", "freeze", "explore"):
        cmd = commands.add_parser(action)
        cmd.add_argument("pilot", type=Path)
        if action == "forms":
            cmd.add_argument("--reviewers", type=int, choices=(2, 3), default=2)
        else:
            cmd.add_argument("logs", type=Path, nargs=3 if action == "explore" else "+",
                             help="Independent JSONL exports (three for exploration, two or three otherwise)")
        cmd.add_argument("--output", type=Path, required=True)
        cmd.add_argument("--config", type=Path, default=Path("configs/pilot_roots.json"))
        cmd.add_argument("--sources", type=Path, default=Path("data/source_registry.json"))
        cmd.add_argument("--raw", type=Path, default=Path("data/raw"))
        if action in ("freeze", "explore"):
            cmd.add_argument("--seed", type=int, required=True)
            cmd.add_argument("--dev-pairs", type=int, required=True)
            cmd.add_argument("--test-pairs", type=int, required=True)
            cmd.add_argument("--protocol-ref", required=True)
    try:
        print(json.dumps(run(parser.parse_args()), ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
