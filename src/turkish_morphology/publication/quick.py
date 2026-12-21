"""Private D015 case audit. Only the rows on a card receive a human decision."""
import argparse
from collections import Counter, defaultdict
from importlib.metadata import version
from itertools import combinations
import json
import logging
from pathlib import Path
import re

from ..data.nominal import CASES, inflect
from ..data.validation import load_jsonl
from ..experiments import sha256
from .audit import summary
from .inventory import CONFIG, POOL, RAW, digest, panel, read, references, tokens
from .review import TEAM, agreement, ballots, material, resolve

MODE = "D015-short-v1"
SEED = 4821
SAMPLE = 24
PLAN = POOL / "short-v1.json"
CASE = dict(zip(CASES, ("Yalın", "Belirtme", "Yönelme", "Bulunma", "Ayrılma", "İlgi")))
FOLD = str.maketrans("çğıöşüâîû", "cgiosuaiu")
# A short, explicitly manual watch list of possible names / lexical collisions.
WATCH = {"baygon", "ücü", "ogun", "vasa", "lil", "çekir"}


def rank(label, value):
    return digest(f"{MODE}:{SEED}:{label}:{value}")


def key(plan):
    return digest(json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def alternatives(readings, gold):
    """Only alternate nominal cases matter for the six-way endpoint."""
    found = set()
    for reading in readings:
        tags = [m.id_ for m, _ in reading.morphemes]
        if "Noun" not in tags:
            continue
        end = tags[len(tags)-tags[::-1].index("Noun"):]
        if "Verb" in end or "Adj" in end:
            continue
        other = next((c for c in end if c in CASES), "Nom")
        if other != gold:
            found.add((reading.dict_item.lemma, CASE[other]))
    return sorted(found)


def sample_cards(groups, size=SAMPLE):
    """Keep every flagged row. Sample distinct unflagged families, then one row each."""
    flagged = {p: [r for r in rows if r["flags"]] for p, rows in groups.items()}
    cards = {p: rows for p, rows in flagged.items() if rows}
    remaining = groups.keys() - cards.keys()
    if len(remaining) < size:
        raise ValueError("Insufficient unflagged families")
    for p in sorted(remaining, key=lambda x: rank("sample",x))[:size]:
        cards[p] = [min(groups[p], key=lambda r: rank("row",r["id"]))]
    return cards


def distribution(cards):
    # Each worker skips every third card in descending workload order.
    order = sorted(cards, key=lambda p: (-len(cards[p]), rank("omit", p)))
    return {name: sorted((p for j,p in enumerate(order) if j % 3 != i),
                         key=lambda p: rank(name,p))
            for i,name in enumerate(TEAM)}


def inspect():
    from zeyrek import MorphAnalyzer
    if version("zeyrek") != "0.1.3":
        raise ValueError("Zeyrek version mismatch")
    audit = summary()
    source, pairs, _ = material()
    indexes, _, _, _ = references(read(CONFIG))
    words = defaultdict(set)
    for index in indexes.values():
        for word in index:
            words[word.translate(FOLD)].add(word)
    origins = {(s,i):(w,l,t) for s,i,w,l,t in tokens(RAW/"tr_gb-ud-test.conllu")}
    logging.getLogger("zeyrek").setLevel(logging.ERROR)
    analyzer = MorphAnalyzer()
    evidence = {r["id"]:r for r in load_jsonl(POOL/"screening.jsonl")}
    aligned = defaultdict(dict)
    for r in load_jsonl(POOL/"candidates.jsonl"):
        aligned[r["pair_id"],tuple(r["morphemes"])][r["root_type"]] = r
    groups = defaultdict(list)
    meta = {}
    for p, item in pairs.items():
        root, nonce = item["lemma"], item["nonce"]
        word, lemma, pos = origins[item["sentence"],item["token"]]
        if (lemma, pos) != (root, "NOUN"):
            raise ValueError("Mismatched source")
        meta[p] = dict(real=root, nonce=nonce, source=word,
                       ref=f'{item["sentence"]} · {item["token"]}')
        for i, bundle in enumerate(panel(), 1):
            real = inflect(root, *bundle)
            fake = inflect(nonce, *bundle)
            both = aligned[p,tuple(real["morphemes"])]
            for kind, target in (("real",real),("nonce",fake)):
                if any(both[kind][k] != v for k,v in target.items()):
                    raise ValueError("Generated surface, segmentation or tags changed")
            if real["segments"][1:] != fake["segments"][1:]:
                raise ValueError("Unmatched suffixes")
            rid, nid = both["real"]["id"], both["nonce"]["id"]
            flags = {}
            n = evidence[nid]["real_readings"]
            if n > 1:
                readings = analyzer._parse(real["surface"])
                if len(readings) != n:
                    raise ValueError("Changed analyzer output")
                other = alternatives(readings, bundle[2])
                if other:
                    flags["case"] = other
            similar = words.get(fake["surface"].translate(FOLD))
            if similar:
                flags["similar"] = sorted(similar)
            if not fake["morphemes"]:
                if nonce in WATCH:
                    flags["name"] = True
                if re.search("[^aeıioöuü]{3}", nonce):
                    flags["cluster"] = True
                if nonce.endswith(("lar","ler","dan","den","dır","dir","dur","dür")):
                    flags["ending"] = True
            owner = {None:"iyelik yok","1SG":"benim","1PL":"bizim","2PL":"sizin"}[bundle[1]]
            number = "Tekil" if bundle[0] == "Sing" else "Çoğul"
            groups[p].append(dict(id=rid, nonce_id=nid, row=i, flags=flags,
                                  real="-".join(real["segments"]), fake="-".join(fake["segments"]),
                                  case=CASE[bundle[2]], info=number+" · "+owner))
    cards = sample_cards(groups)
    return dict(mode=MODE, inventory=source, seed=SEED, sample=SAMPLE,
                total_pairs=len(groups), total_forms=audit["manifest"]["rows"],
                cards={p:dict(**meta[p], rows=rows) for p,rows in cards.items()},
                assigned=distribution(cards))


def tasks(plan):
    return {s:set(ids) for s,ids in plan["assigned"].items()}


def receipt(plan):
    cards = plan["cards"]
    flags = Counter(k for card in cards.values() for r in card["rows"] for k in r["flags"])
    n = sum(len(c["rows"]) for c in cards.values())
    return dict(mode=MODE, digest=key(plan), total_forms=plan["total_forms"],
                flagged_pairs=len(cards)-plan["sample"], flagged_rows=n-plan["sample"],
                flag_counts=flags, sample_pairs=plan["sample"], selected_pairs=len(cards),
                selected_rows=n, automatic_only_pairs=plan["total_pairs"]-len(cards),
                automatic_only_forms=plan["total_forms"]-2*n,
                workloads={s:dict(cards=len(ids),rows=sum(len(cards[p]["rows"]) for p in ids))
                           for s,ids in tasks(plan).items()})


def verified(path):
    plan = read(path)
    source, pairs, _ = material()
    cards = plan["cards"]
    if (plan["mode"] != MODE or plan["inventory"] != source or not cards.keys() <= pairs.keys()
            or plan["assigned"] != distribution({p:c["rows"] for p,c in cards.items()})
            or receipt(plan) != read(Path("reports/D015/short-audit.json"))):
        raise ValueError("Changed short review plan")
    return plan


def render(plan, folder):
    template = Path(__file__).with_name("quick.html").read_text(encoding="utf8")
    folder.mkdir(exist_ok=False)
    for name, ids in plan["assigned"].items():
        cards = [dict(pair_id=p, **plan["cards"][p]) for p in ids]
        payload = json.dumps(cards, ensure_ascii=False).replace("<",r"\u003c")
        page = template.replace("__NAME__",name).replace("__KEY__",key(plan)).replace("__CARDS__",payload)
        with (folder/f"Kisa-{name}.html").open("x",encoding="utf8",newline="\n") as stream:
            stream.write(page)


def row_ids(card):
    return [[r["id"],r["nonce_id"]] for r in card["rows"]]


def evaluate(plan, logs):
    cards = plan["cards"]
    work = tasks(plan)
    votes = ballots(logs,key(plan),cards,work)
    for log in logs:
        for a in log:
            if (a["mode"] != MODE or a["rows"] != row_ids(cards[a["pair_id"]])
                    or type(a["checked"]) is not bool):
                raise ValueError("Wrong mode or coverage")
    outcomes = resolve(cards,{"failed_families":[]},votes,work)
    stats = {a+"/"+b:agreement({"A":votes[a],"B":votes[b]}) for a,b in combinations(TEAM,2)}
    categories = {p:"flagged" if c["rows"][0]["flags"] else "sample" for p,c in cards.items()}
    # An accepted card only covers its listed rows, never a whole paradigm.
    return dict(**receipt(plan), agreement=stats, released=False, proposed_split=None,
                outcomes=outcomes, reviewed_scope={p:row_ids(c) for p,c in cards.items()},
                counts={g:Counter(x for p,x in outcomes.items() if categories[p]==g)
                        for g in ("flagged","sample")},
                missing_by_reviewer={s:sorted(ids-votes[s].keys()) for s,ids in work.items()},
                follow_up=[p for p,state in outcomes.items() if state!="accepted"],
                sample_alert=any(outcomes[p]!="accepted" for p,g in categories.items() if g=="sample"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cmds = cli.add_subparsers(dest="action",required=True)
    cmds.add_parser("scan")
    cmds.add_parser("forms").add_argument("folder",type=Path)
    cmd = cmds.add_parser("compare")
    cmd.add_argument("files",type=Path,nargs=3)
    cmd.add_argument("--out",type=Path,required=True)
    args = cli.parse_args()
    if args.action=="scan":
        plan = inspect()
        with PLAN.open("x",encoding="utf8",newline="\n") as f:
            print(json.dumps(plan,ensure_ascii=False,indent=2),file=f)
        with Path("reports/D015/short-audit.json").open("x",encoding="utf8",newline="\n") as f:
            print(json.dumps(receipt(plan),indent=2),file=f)
        print(receipt(plan))
    elif args.action=="forms":
        render(verified(PLAN),args.folder)
    else:
        result = evaluate(verified(PLAN),[load_jsonl(p) for p in args.files])
        result["files"] = [sha256(p) for p in args.files]
        with args.out.open("x",encoding="utf8") as f:
            json.dump(result,f,indent=2)
