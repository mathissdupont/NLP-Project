"""Expand a reviewed pilot into a local, explicitly pending candidate pool."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path

from ..experiments import git_state, sha256
from .handoff import check_matched_bundles
from .pilot import generate, read_roots, review_template, support
from .review import compare, verify_candidates
from .screening import build_index, screen
from .validation import load_jsonl, validate_records


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def templates(records, report, inventory):
    """Only a matched, unanimously accepted pair can supply a transfer template."""
    check_matched_bundles(records)
    strata = {p["pair_id"]: p["stratum"] for p in inventory}
    groups = defaultdict(list)
    for row in records:
        groups[row["pair_id"], tuple(row["morphemes"])].append(row)
    by_class = defaultdict(dict)
    anchors = defaultdict(list)
    for (pair, codes), rows in groups.items():
        if all(report["outcomes"][r["id"]] == "accept" for r in rows):
            ids = [r["id"] for r in rows]
            by_class[strata[pair]].setdefault(codes, []).extend(ids)
            anchors[pair].extend(ids)
    return by_class, anchors


def separate_disputed_roots(original, report, generated):
    """Hold both sides of old families whose bare form lacks consensus."""
    disputed = {r["pair_id"] for r in original
                if not r["morphemes"] and report["outcomes"][r["id"]] != "accept"}
    pending, held = [], []
    for row in generated:
        if row["pair_id"] in disputed:
            held.append(dict(row, notes=row["notes"] + " Hold for unresolved bare root."))
        else:
            pending.append(row)
    return pending, held


def derive(original, report, inventory, full, additions, new_inventory):
    patterns, anchors = templates(original, report, inventory)
    original_ids = {r["id"] for r in original}
    full_ids = {r["id"] for r in full}
    if not original_ids <= full_ids:
        raise ValueError("Full paradigm lost existing candidates")
    strata = {r["pair_id"]: r["stratum"] for r in new_inventory}
    if set(strata).intersection(r["pair_id"] for r in inventory):
        raise ValueError("New family reused an original pair ID")
    generated, lineage, withheld = [], [], []
    for row in full + additions:
        if row["id"] in original_ids:
            continue
        pair, codes = row["pair_id"], tuple(row["morphemes"])
        if pair in strata:
            origin = "matched-transfer"
            parents = patterns.get(strata[pair], {}).get(codes)
        else:
            origin = "paradigm-extension"
            parents = anchors.get(pair)
        if not parents:
            withheld.append({"id": row["id"], "pair_id": pair, "reason": "no-matched-support"})
            continue
        generated.append(dict(
            row, reviewers=[], split="unassigned", validation_status="pending",
            screening_status="pending" if row["root_type"] == "nonce" else "not_applicable",
            notes=f"Automatic pilot candidate ({origin}). No human vote. See lineage.jsonl.",
        ))
        lineage.append({"id": row["id"], "origin": origin, "supporting_ids": parents})
    if not generated:
        raise ValueError("No eligible pairs for expansion")
    check_matched_bundles(generated)
    return generated, lineage, withheld


def check_pool(records, registry, corpus, dictionary):
    report = validate_records(records, sources=registry)
    if not report.valid:
        raise ValueError("\n".join(report.errors))
    check_matched_bundles(records)
    evidence = list(screen(records, registry, corpus, dictionary))
    nonce = [r for r in records if r["root_type"] == "nonce"]
    expected = {(r["root_id"], i, s) for r in nonce for i in (None, r["id"])
                for s in ("ud-tr-gb", "zemberek-master")}
    keys = {(r["root_id"], r["example_id"], r["source_id"]) for r in evidence}
    if keys != expected or len(keys) != len(evidence) or any(r["hits"] for r in evidence):
        raise ValueError("Incomplete screening or exact match in expanded pool")
    return evidence


def expand(pilot, logs, output, *, raw=Path("data/raw"), registry=Path("data/source_registry.json"),
           config=Path("configs/pilot_roots.json"), extension=Path("configs/pilot_extension.json")):
    if output.exists():
        raise FileExistsError(output)
    parent, original = verify_candidates(pilot, raw, config, registry)
    corpus, dictionary = raw / "tr_gb-ud-test.conllu", raw / "master-dictionary.dict"
    inventory = load_jsonl(pilot / "inventory.jsonl")
    if len(logs) != 3:
        raise ValueError("All three review logs are required")
    hashes = [sha256(p) for p in logs]
    votes = [load_jsonl(p) for p in logs]
    report = compare(original, parent["file_sha256"]["candidates.jsonl"], *votes)
    if report["paired_votes"] != len(original) or hashes != [sha256(p) for p in logs]:
        raise ValueError("Missing reviews or changed input")
    base, extra, sources = _read(config), _read(extension), _read(registry)
    source_map = {s["source_id"]: s for s in sources["sources"]}
    indexes = {k: build_index(source_map[k], path) for k, path in (
        ("ud-tr-gb", corpus), ("zemberek-master", dictionary))}
    roots = read_roots(corpus, base["tokens"])
    old_inventory, attempts, full, old_excluded = generate(base, roots, indexes, panel=None)
    if old_inventory != inventory:
        raise ValueError("Original families changed")
    reserved = set(parent["exclude_from_main_test"])
    fresh = read_roots(corpus, extra["tokens"])
    if reserved.intersection(fresh):
        raise ValueError("New root already used in pilot")
    new_inventory, new_attempts, additions, excluded = generate(
        extra, fresh, indexes, pair_offset=len(inventory), reserved=reserved)
    sizes = Counter(row["stratum"] for row in new_inventory)
    if set(sizes) != {row["stratum"] for row in inventory} or len(set(sizes.values())) != 1:
        raise ValueError("Supply equal numbers of new pairs in all pilot strata")
    generated, lineage, withheld = derive(original, report, inventory, full, additions, new_inventory)
    candidates, held = separate_disputed_roots(original, report, generated)
    combined = original + candidates + held
    evidence = check_pool(combined, sources, corpus, dictionary)
    pending = []
    by_slot = {log[0]["slot"]: {v["example_id"]: v for v in log} for log in votes}
    for row in original:
        key = row["id"]
        if key in report["pending"]:
            pending.append({"id": key, "pair_id": row["pair_id"], "surface": row["surface"],
                            "reason": report["pending"][key],
                            "analyses": {slot: {f: by_slot[slot][key][f] for f in
                                               ("decision", "segments", "features", "reason")}
                                         for slot in sorted(by_slot)}})
    files = {
        "candidates": candidates, "held": held, "combined": combined, "lineage": lineage,
        "review-template": review_template(candidates), "unresolved": pending,
        "inventory": inventory + new_inventory, "attempts": attempts + new_attempts,
        "screening": evidence, "exclusions": old_excluded + excluded, "withheld": withheld,
    }
    output.mkdir(parents=True, exist_ok=False)
    digests = {}
    for name, rows in files.items():
        path = output / f"{name}.jsonl"
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                print(json.dumps(row, ensure_ascii=False, sort_keys=True), file=stream)
        digests[path.name] = sha256(path)
    manifest = {
        "version": extra["version"], "stage": "pilot-expansion-pending", "seed": extra["seed"],
        "created_utc": datetime.now(timezone.utc).isoformat(), "git": git_state(config.parent),
        "base_manifest_sha256": sha256(pilot / "manifest.json"), "review_sha256": hashes,
        "extension_sha256": sha256(extension), "registry_sha256": sha256(registry),
        "code_sha256": {p.name: sha256(p) for p in Path(__file__).parent.glob("*.py")},
        "rows": {k: len(v) for k, v in files.items()}, "file_sha256": digests,
        "original_review_counts": report["counts"],
        "generation_counts": Counter(r["origin"] for r in lineage),
        "new_pairs_by_stratum": sizes, "candidate_support": support(candidates),
        "held_families": sorted({r["pair_id"] for r in held}),
        "exclude_from_main_test": sorted(reserved | set(fresh) | {a["nonce"] for a in new_attempts}),
        "scope": "Exploratory only. No votes transferred. No partitions or approvals assigned.",
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n",
                                          encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("logs", nargs=3, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = expand(args.pilot, args.logs, args.output)
    print(json.dumps({k: result[k] for k in ("rows", "original_review_counts", "generation_counts")}))
