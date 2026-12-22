"""Post-hoc, aggregate-only D015 diagnostics. Run from the project root."""
import json
from collections import Counter, defaultdict
from functools import partial
from pathlib import Path
from statistics import mean, stdev

from scipy.stats import t
from sklearn.metrics import f1_score

from turkish_morphology.probing.models import select_classifier
from turkish_morphology.publication.endings import tail
from turkish_morphology.publication.short_run import CASES, inputs, read, sha256

RUN = Path("results/runs/d015-short-v1")
DEV = Path(".cache/tr_boun-ud-dev.conllu")
DIGEST = "b3531bb26337b3ef258796e6948d2c3469e71704613b9373cd87f341409e2d8d"


def natural():
    if sha256(DEV) != DIGEST:
        raise ValueError("Incorrect UD Turkish BOUN development file")
    for line in DEV.read_text(encoding="utf8").splitlines():
        fields = line.split("\t")
        if len(fields) != 10 or not fields[0].isdigit() or fields[3] != "NOUN":
            continue
        feats = dict(val.split("=", 1) for val in fields[5].split("|") if "=" in val)
        if feats.get("Case") in CASES:
            yield dict(surface=fields[1], root=fields[2], features=feats)


def words(rows):
    return [r["surface"] for r in rows]


def labels(rows):
    return [r["features"]["Case"] for r in rows]


def f1(rows, pred):
    return float(f1_score(labels(rows), pred, average="macro", labels=list(CASES), zero_division=0))


def describe(rows, clf):
    x, y = words(rows), labels(rows)
    pred = clf.predict(x).tolist()
    groups = defaultdict(set)
    for word, label in zip(x, y, strict=True):
        groups[word[-2:]].add(label)
    return dict(n=len(y), support=Counter(y), distinct=len(groups),
                multi_case=sum(len(c) > 1 for c in groups.values()),
                tokens_multi_case=sum(len(groups[w[-2:]]) > 1 for w in x),
                errors=sum(a != b for a, b in zip(y, pred, strict=True)),
                macro_f1=f1(rows, pred) if set(y) == set(CASES) else None)


def check():
    rows, _, meta, stack = inputs()
    if read(RUN / "split.json") != meta:
        raise ValueError("Unexpected data or review split")
    def subset(split, side):
        return [r for r in rows if r["split"] == split and r["root_type"] == side]

    train, dev = subset("train", "real"), subset("dev", "real")
    clf, selection = select_classifier(
        words(train), labels(train), words(dev), labels(dev), CASES, stack["probe"],
        meta["solver"], character=True, character_analyzer=partial(tail, width=2))
    test = subset("test", "nonce")
    real = subset("test", "real")
    key = lambda r: (r["pair_id"], tuple(r["morphemes"]))
    paired = {key(r): r["surface"] for r in real}
    panel = [r for r in test if r["panel"] != "N"]
    pred = read(RUN / "end2-pred.json")["primary"]
    last = read(RUN / "mbert_last-pred.json")["primary"]
    if [pred[r["id"]] for r in test + real] != clf.predict(words(test + real)).tolist():
        raise ValueError("D015 prediction mismatch")
    families = defaultdict(list)
    for r in test:
        families[r["pair_id"]].append(r)
    gaps = [f1(group, [pred[r["id"]] for r in group]) -
            f1(group, [last[r["id"]] for r in group]) for group in families.values()]
    n = len(gaps)
    radius = float(t.ppf(.975, n - 1) * stdev(gaps) / n ** .5)
    outside = list(natural())
    alpha = [r for r in outside if r["surface"].isalpha()]
    known = {r["root"] for r in train + dev}
    return dict(
        selected_c=selection["selected_c"],
        nonce=describe(test, clf), real=describe(real, clf),
        shared=sum(paired[key(r)][-2:] == r["surface"][-2:] for r in test),
        panel=describe(panel, clf),
        bare=describe([r for r in test if not r["morphemes"]], clf),
        affixed=describe([r for r in test if r["morphemes"]], clf),
        unpossessed=Counter(r["features"]["Case"] for r in test
                            if r["features"]["Possession"] == "No"),
        end2_minus_mbert_last_family=dict(n=n, mean=mean(gaps),
            conditional_t95=[mean(gaps)-radius, mean(gaps)+radius]),
        boun_dev_sha256=DIGEST, boun_dev=describe(outside, clf),
        boun_alphabetic=describe(alpha, clf),
        boun_dev_without_train_dev_lemmas=describe([r for r in outside if r["root"] not in known], clf))


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, allow_nan=False))
