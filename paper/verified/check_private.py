"""Read-only audit of the exploratory D015 handoff. Run from a private staging directory."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from turkish_morphology.config import load_config
from turkish_morphology.data.handoff import check_matched_bundles, check_ordered_ids
from turkish_morphology.data.nominal import CASES, inflect
from turkish_morphology.data.validation import load_jsonl, turkish_lower, validate_records
from turkish_morphology.experiments import sha256
from turkish_morphology.publication import inventory, quick
from turkish_morphology.publication.audit import summary
from turkish_morphology.publication.inventory import CONFIG, PACKET, POOL, PRIOR, SOURCE, panel, read
from turkish_morphology.publication.review import allocate
from turkish_morphology.publication.short_run import STACK


REPORTS = Path(__file__).resolve().parents[2] / "reports"
SPLIT = Path("results/runs/d015-short-v1/split.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_partitions(groups, expected, pairs):
    require({k: len(ids) for k, ids in groups.items()} == expected, "Wrong partition sizes")
    roles = {p: k for k, ids in groups.items() for p in ids}
    require(len(roles) == sum(expected.values()) and roles.keys() == set(pairs),
            "Repeated or missing family")
    return roles


def check_forms(rows):
    check_matched_bundles(rows)
    suffixes = {}
    for row in rows:
        f = row["features"]
        person = f["Person[psor]"]
        owner = person + {"Sing": "SG", "Plur": "PL"}[f["Number[psor]"]] if person else None
        generated = inflect(row["root"], f["Number"], owner, f["Case"])
        require(all(row[k] == v for k, v in generated.items()), "Inflection mismatch")
        key = row["pair_id"], tuple(row["morphemes"])
        segments = row["segments"][1:]
        require(suffixes.setdefault(key, segments) == segments, "Unequal paired suffixes")
    require(len(suffixes) * 2 == len(rows), "Repeated morpheme sequence")


def check_separation(groups):
    for field in ("root", "surface"):
        values = [{turkish_lower(r[field]) for r in rows} for rows in groups]
        require(all(a.isdisjoint(b) for a, b in combinations(values, 2)),
                f"Normalized {field} overlap")


def check_holdout(fit, held):
    def features(rows):
        return {(k, v) for r in rows for k, v in r["features"].items()}

    def bundles(rows):
        return {tuple(r["morphemes"]) for r in rows}

    require(fit and held and bundles(fit).isdisjoint(bundles(held)), "Bundle overlap or empty arm")
    require(features(held) <= features(fit), "Missing feature support")
    require({m for b in bundles(held) for m in b} <= {m for b in bundles(fit) for m in b},
            "Missing morpheme support")


def check_cards(plan, roles, split):
    # Recreate the questions and their scope. The handoff has no individual votes.
    require(quick.receipt(plan) == read(REPORTS / "D015/short-audit.json")
            and quick.key(plan) == split["review"]["plan"], "Review plan changed")
    cards = plan["cards"]
    require(set(split["excluded"]) <= cards.keys(), "Exclusion outside review")
    selected = [p for p in cards if roles[p] in split["roles"]]
    displayed = [r for p in selected for r in cards[p]["rows"]]
    require((len(selected), 2 * len(displayed)) ==
            (split["selected_audited_pairs"], split["selected_audited_forms"]),
            "Selected review scope mismatch")
    flags = Counter(roles[p] for p in selected for r in cards[p]["rows"] if "case" in r["flags"])
    return dict(displayed_forms=2 * len(displayed), families=len(selected),
                possible_alternative_case=dict(flags))


def verify():
    from turkish_morphology.diagnostics import composition

    report = read(REPORTS / "D015/exploratory.json")
    split = read(SPLIT)
    require(summary() == read(REPORTS / "D015/inventory-summary.json"), "Inventory mismatch")
    require(split["inventory"] == sha256(POOL / "candidates.jsonl")
            and split["config"] == sha256(CONFIG) and split["stack"] == sha256(STACK)
            and split["release"] is False, "Unexpected split or configuration")
    for k in ("review", "seed", "solver", "layers", "selected_audited_pairs", "selected_audited_forms"):
        require(split[k] == report[k], f"Aggregate mismatch in {k}")
    pilot = load_jsonl(PRIOR / "dataset.jsonl")
    packet = load_jsonl(PACKET / "candidates.jsonl")
    rows = load_jsonl(POOL / "candidates.jsonl")
    pilot_split = read(PRIOR / "split.json")
    old = read(PACKET / "manifest.json")
    require(old["status"] == "pending" and old["release"] is False
            and old["pilot_split_sha256"] == sha256(PRIOR / "split.json")
            and all(sha256(PACKET / name) == digest for name, digest in old["file_sha256"].items()),
            "Earlier packet mismatch")
    pilot_roles = check_partitions(pilot_split["pairs"], dict(train=26, dev=5, test=5),
                                   {r["pair_id"] for r in pilot})
    require(all(pilot_roles[r["pair_id"]] == r["split"] for r in pilot), "D014 split mismatch")
    require([len(pilot), len(packet), len(rows)] == [1632, 666, 16800], "Unexpected inventory sizes")
    require(validate_records(pilot, release=True, sources=read(SOURCE)).valid, "D014 release check")
    for group in (pilot, packet, rows):
        check_forms(group)
    check_separation([pilot, packet, rows])
    masked = composition(pilot)
    pilot_fit, dev, test = [[r for r in pilot if r["id"] in masked and r["split"] == part
                             and r["root_type"] == "real"] for part in ("train", "dev", "test")]
    check_holdout(pilot_fit, dev + test)
    require([len(pilot_fit), len(dev), len(test)] == [362, 24, 20], "D014 composition counts")

    pairs = {x["pair_id"]: x for x in load_jsonl(POOL / "inventory.jsonl")}
    roles = check_partitions(dict(split["roles"], excluded=split["excluded"], reserve=split["reserve"]),
                             dict(report["roles"], excluded=report["n_excluded"], reserve=report["n_reserve"]),
                             pairs)
    eligible = {p: item for p, item in pairs.items() if roles[p] != "excluded"}
    require(allocate(eligible, read(CONFIG)) == split["roles"], "Seeded allocation mismatch")
    require(Counter(r["reason"] for r in load_jsonl(POOL / "rejected.jsonl")) ==
            {"family or form collision": 11, "no match": 10}, "Early rejection counts changed")
    arms = {tuple(inflect("ev", *key)["morphemes"]): arm for key, arm in panel().items()}
    screening = {x["id"]: x["panel"] for x in load_jsonl(POOL / "screening.jsonl")}
    selected = []
    for row in rows:
        arm = arms[tuple(row["morphemes"])]
        if row["root_type"] == "nonce":
            require(arm == screening[row["id"]], "Wrong panel in screening evidence")
        role = roles[row["pair_id"]]
        if role in split["roles"]:
            selected.append(dict(row, panel=arm, split=role))
    check_ordered_ids(split["row_ids"], [r["id"] for r in selected])
    groups = {s: [r for r in selected if r["split"] == s] for s in split["roles"]}
    check_separation(groups.values())
    support = {}
    for role, group in groups.items():
        expected = len(split["roles"][role]) * 5
        counts = Counter((r["root_type"], r["features"]["Case"]) for r in group)
        require(counts == {(s, c): expected for s in ("real", "nonce") for c in CASES},
                "Unexpected case support")
        support[role] = expected
    for arm, other in (("A", "B"), ("B", "A")):
        fit = [r for r in groups["train"] if r["root_type"] == "real" and r["panel"] != other]
        held = [r for r in groups["test"] if r["panel"] == other]
        require((len(fit), len(held)) == (1728, 2880), "D015 crossed sample sizes")
        check_holdout(fit, held)
    audit = check_cards(quick.inspect(), roles, split)
    require(audit["possible_alternative_case"] == dict(train=18, dev=3, test=26),
            "Manuscript alternative-case counts changed")
    print(json.dumps(dict(forms=len(selected), per_case_per_side=support, review=audit, release=False)))
    return selected, split, report


def replay(rows, split, report):
    from turkish_morphology.publication.short_scores import fit_model

    with TemporaryDirectory() as directory:
        base = Path(directory)
        require(inventory.make(base / "pool") == read(POOL / "manifest.json"), "Regeneration mismatch")
        for name in ("majority", "char", "char10", "end2", "end4"):
            fit_model(base, name, rows, {}, split, load_config(STACK))
            require(read(base / f"{name}-metrics.json") == report["metrics"][name],
                    f"Archived metrics differ for {name}")
    print("Candidate replay and five baseline checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="Also regenerate candidates and refit baselines")
    args = parser.parse_args()
    inputs = verify()
    if args.replay:
        replay(*inputs)
