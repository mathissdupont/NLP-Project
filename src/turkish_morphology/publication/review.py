"""Independent family-level reference review. Never impute an absent response."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
from pathlib import Path

from ..data.validation import load_jsonl, turkish_lower
from ..experiments import sha256
from .inventory import CONFIG, POOL, RAW, SOURCE, read, digest, tokens
from .preflight import checked


def material():
    manifest = checked()
    checks = read(POOL/"tokenizers.json")
    if (checks["inventory"] != manifest["files"]["candidates.jsonl"]
            or checks["csv_sha256"] != sha256(POOL/"covariates.csv")):
        raise ValueError("Changed preflight inputs")
    key = digest(sha256(POOL/"manifest.json")+sha256(POOL/"tokenizers.json"))
    inventory = {r["pair_id"]:r for r in load_jsonl(POOL/"inventory.jsonl")}
    return key, inventory, checks


TEAM = ("Samet", "Halil", "Fatmanur")


def assignment(pairs):
    # Rotate the omitted member across the inventory, independent of scores.
    order = sorted(pairs, key=lambda p: digest("team-v1:" + p))
    return {name: {p for i, p in enumerate(order) if i % 3 != j}
            for j, name in enumerate(TEAM)}


def forms(folder, team=False):
    key, pairs, checks = material()
    source = RAW / "tr_gb-ud-test.conllu"
    spec = next(s for s in read(SOURCE)["sources"] if s["source_id"] == "ud-tr-gb")
    if sha256(source) != spec["sha256"]:
        raise ValueError("Source changed")
    index = {(s,t): (w,l,pos) for s,t,w,l,pos in tokens(source)}
    groups = defaultdict(dict)
    for r in load_jsonl(POOL/"candidates.jsonl"):
        groups[r["pair_id"]].setdefault(tuple(r["morphemes"]), {})[r["root_type"]] = r
    evidence = {r["id"]:r for r in load_jsonl(POOL/"screening.jsonl")}
    items = []
    for pid, item in pairs.items():
        examples = []
        for codes, group in groups[pid].items():
            real, nonce = group["real"], group["nonce"]
            e = evidence[nonce["id"]]
            if any(e["hits"].values()) or e["nonce_readings"]:
                raise ValueError("Unexpected lexical match")
            examples.append(["-".join(x["segments"]) for x in (real,nonce)] +
                            [real["features"]["Case"], " + ".join(codes) or "∅", e["real_readings"]])
        word, lemma, pos = index[item["sentence"],item["token"]]
        if lemma != item["lemma"] or pos != "NOUN" or len(examples) != 30:
            raise ValueError("Invalid source reference or incomplete family")
        items.append(dict(item, source_word=word, forms=examples))
    page = Path(__file__).with_name("review.html").read_text(encoding="utf8")
    folder.mkdir(exist_ok=False)
    tasks = assignment(pairs) if team else {name: set(pairs) for name in ("A", "B")}
    for slot, work in tasks.items():
        subset = [x for x in items if x["pair_id"] in work]
        body = json.dumps(sorted(subset,key=lambda x:digest(slot+x["pair_id"])),
                          ensure_ascii=False).replace("<",r"\u003c")
        html = page.replace("__KEY__",key).replace("__SLOT__",slot).replace("__ROWS__",body)
        with (folder/f"review-{slot}.html").open("x",encoding="utf8") as f:
            f.write(html)


def ballots(logs, key, known, tasks=None):
    if tasks is None:
        tasks = {name: known for name in ("A", "B")}
    reviewers, result = set(), {}
    for entries in logs:
        if not entries:
            raise ValueError("Empty review")
        name = entries[0]["reviewer"].strip()
        slot = entries[0]["slot"]
        if (not name or turkish_lower(name) in reviewers or slot in result or slot not in tasks
                or (slot in TEAM and name != slot)):
            raise ValueError("Provide distinct reviewers and slots")
        reviewers.add(turkish_lower(name))
        votes = {}
        for row in entries:
            pair = row["pair_id"]
            if (row["digest"] != key or row["reviewer"] != name or row["slot"] != slot
                    or pair not in tasks[slot] or pair in votes or not row["reason"].strip()
                    or row["decision"] not in ("accept","reject","unsure")
                    or datetime.fromisoformat(row["utc"]).utcoffset() != timedelta(0)
                    or (row["decision"]=="accept" and row["checked"] is not True)):
                raise ValueError("Invalid vote, changed reviewer or wrong inventory")
            votes[pair] = row["decision"]
        result[slot] = votes
    if result.keys() != tasks.keys():
        raise ValueError("One file per assigned reviewer required")
    return result


def allocate(pairs, cfg):
    # Equal-probability deterministic subsampling, then 10-family blocks
    # ordered by stratum and frequency. No model outputs enter allocation.
    counts = cfg["design"]
    needed = sum(counts.values())
    if len(pairs) < needed or counts != {"train":96, "dev":24, "test":120}:
        raise ValueError("Insufficient accepted pairs or changed D015 design")
    seed = cfg["seed"]
    chosen = sorted(pairs, key=lambda p:digest(f"{seed}:sample:{p}"))[:needed]
    chosen.sort(key=lambda p:(pairs[p]["stratum"],pairs[p]["count"]))
    parts = defaultdict(list)
    for i in range(0, needed, 10):
        block = sorted(chosen[i:i+10], key=lambda p:digest(f"{seed}:block:{p}"))
        parts["dev"].append(block[0])
        parts["train"].extend(block[1:5])
        parts["test"].extend(block[5:])
    return dict(parts)


def agreement(votes):
    """Three-way unweighted agreement on jointly rated pairs only."""
    choices = ("accept", "reject", "unsure")
    a, b = votes["A"], votes["B"]
    common = a.keys() & b.keys()
    cells = Counter((a[p], b[p]) for p in common)
    table = {x: {y: cells[x, y] for y in choices} for x in choices}
    n = len(common)
    same = sum(cells[x, x] for x in choices)
    chance = sum(sum(table[x].values()) * sum(table[y][x] for y in choices) for x in choices)
    return dict(n=n, rows_A_columns_B=table, raw=same/n if n else None,
                kappa=(n*same-chance)/(n*n-chance) if n*n > chance else None)


def resolve(pairs, checks, votes, tasks):
    outcomes = {}
    for pair in pairs:
        assigned = [votes[s].get(pair) for s, ids in tasks.items() if pair in ids]
        if len(assigned) != 2:
            raise ValueError("Expected exactly two reviewers")
        sides = set(assigned)
        if pair in checks["failed_families"]:
            state = "alignment"
        elif None in sides:
            state = "missing"
        elif sides == {"accept"}:
            state = "accepted"
        elif sides == {"reject"}:
            state = "rejected"
        else:
            state = "unresolved"
        outcomes[pair] = state
    return outcomes


def compare(paths, output):
    key, pairs, checks = material()
    tasks = assignment(pairs) if len(paths) == 3 else {s: set(pairs) for s in ("A", "B")}
    votes = ballots([load_jsonl(p) for p in paths], key, pairs, tasks)
    outcomes = resolve(pairs, checks, votes, tasks)
    if len(paths) == 3:
        from itertools import combinations
        stats = {a + "/" + b: agreement({"A": votes[a], "B": votes[b]})
                 for a, b in combinations(TEAM, 2)}
    else:
        stats = agreement(votes)
    counts = Counter(outcomes.values())
    accepted = {p:pairs[p] for p,x in outcomes.items() if x=="accepted"}
    split = None
    if not counts["missing"] and not counts["unresolved"] and len(accepted)>=240:
        split = allocate(accepted, read(CONFIG))
    report = dict(digest=key, review_files=[sha256(p) for p in paths], counts=counts,
                  agreement=stats, outcomes=outcomes, proposed_split=split, released=False,
                  missing_by_reviewer={s: sorted(ids-votes[s].keys()) for s,ids in tasks.items()},
                  unresolved=[p for p,state in outcomes.items() if state=="unresolved"],
                  note="Allocation only. Original responses retained separately.")
    with output.open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action",required=True)
    commands.add_parser("forms").add_argument("--folder", type=Path, default=POOL/"forms")
    commands.add_parser("team").add_argument("--folder",type=Path,default=POOL/"team")
    cmd = commands.add_parser("compare")
    cmd.add_argument("files", type=Path,nargs="+")
    cmd.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    if args.action in ("forms", "team"):
        forms(args.folder, args.action == "team")
    else:
        if len(args.files) not in (2,3):
            parser.error("Provide both A/B files or all three team files")
        compare(args.files, args.out)
