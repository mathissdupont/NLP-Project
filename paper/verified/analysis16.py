"""D016. Rebuild aggregate tables without publishing any individual observations."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from diagnostic import CASES, DEV, DIGEST, RUN, inputs, labels, read, sha256, words
from holdout import PLAN, TEST_SHA, digest, source_rows
from turkish_morphology.evaluation.metrics import classification_scores
from turkish_morphology.publication.short_report import check_panel, verify
from turkish_morphology.publication.short_run import LAYERS, write

SEED, REPS = 4821, 10000
PILOT = Path("results/runs/expanded-d014/20261221T150517354489Z-24a78dd6")


def balanced(rows):
    groups = defaultdict(lambda: defaultdict(list))
    for i, r in enumerate(rows):
        if len(r["surface"]) >= 2:
            groups[r["surface"][-2:]][r["features"]["Case"]].append(i)

    def key(i):
        r = rows[i]
        return hashlib.sha256(f"{SEED}|{r['sentence']}|{r['word_id']}".encode()).digest()

    selected, ceiling, n = [], 0, 0
    for cases in groups.values():
        if len(cases) < 2:
            continue
        minimum = min(map(len, cases.values()))
        n += 1
        ceiling += minimum
        for ids in cases.values():
            selected.extend(sorted(ids, key=key)[:minimum])
    if not selected:
        raise ValueError("No ambiguous endings")
    return sorted(selected), n, ceiling / len(selected)


def interval(samples):
    valid = np.asarray(samples)
    valid = valid[np.isfinite(valid)]
    if not len(valid):
        raise ValueError("No supported draws")
    return dict(valid=len(valid), missing=len(samples)-len(valid),
                percentiles=np.quantile(valid, [.025, .975]).tolist())


def sentence_gap(rows, first, second, draws=REPS):
    """Aggregate confusion matrices before computing each resampled F1."""
    sentences = sorted({r["sentence"] for r in rows})
    lookup = {s:i for i,s in enumerate(sentences)}
    counts = np.zeros((len(sentences), 2, len(CASES), len(CASES)), dtype=np.int64)
    for r, a, b in zip(rows, first, second, strict=True):
        gold = CASES.index(r["features"]["Case"])
        for j, guess in enumerate((a, b)):
            counts[lookup[r["sentence"]], j, gold, CASES.index(guess)] += 1

    def difference(cm):
        support = cm.sum(-1)
        valid = (support > 0).all(axis=(-1, -2))
        f1 = (2 * np.diagonal(cm, axis1=-2, axis2=-1)
              / np.maximum(support + cm.sum(-2), 1)).mean(-1)
        return np.where(valid, f1[..., 0] - f1[..., 1], np.nan)

    rng = np.random.default_rng(SEED)
    values = []
    n = len(sentences)
    for start in range(0, draws, 128):
        ids = rng.integers(n, size=(min(128, draws-start), n))
        weights = np.stack([np.bincount(x, minlength=n) for x in ids])
        cm = (weights @ counts.reshape(n, -1)).reshape((-1,) + counts.shape[1:])
        values.extend(difference(cm))
    return dict(sentences=n, estimate=float(difference(counts.sum(0))), **interval(values))


def corpus(path, fitting):
    packet = read(path)
    source = list(source_rows())
    eligible = [r for r in source if r["surface"].isalpha()]
    kept = {tuple(x) for x in packet["aligned"]}
    rows = [r for r in eligible if (r["sentence"], r["word_id"]) in kept]
    if (packet["test"] != TEST_SHA or packet["plan"] != sha256(PLAN)
            or packet["split"] != sha256(RUN/"split.json") or packet["order"] != digest(rows)
            or len(rows) != len(packet["aligned"])):
        raise ValueError("Unexpected inputs or row order")
    predictions = packet["predictions"]
    if packet["regularization"] != {k:v["c"] for k,v in read(Path(__file__).with_name("transfer.json")).items()
                                     if isinstance(v, dict)} or predictions.keys() != packet["regularization"].keys():
        raise ValueError("Methods or settings changed")
    if any(len(v) != len(rows) for v in predictions.values()):
        raise ValueError("Incomplete predictions")
    stems = {r["root"] for r in fitting}
    if sha256(DEV) != DIGEST:
        raise ValueError("Unexpected BOUN development file")
    # Exclude every annotated FORM, including other POS and multiword tokens.
    known = set(words(fitting))
    for line in DEV.read_text(encoding="utf8").splitlines():
        fields = line.split("\t")
        if len(fields) == 10 and not line.startswith("#"):
            known.add(fields[1])
    novel = [i for i,r in enumerate(rows) if r["root"] not in stems]
    if novel != packet["novel"]:
        raise ValueError("Changed novel lemma set")
    stress, endings, ceiling = balanced(rows)
    subsets = dict(common=range(len(rows)), novel_lemma=novel,
                   novel_form=[i for i,r in enumerate(rows) if r["surface"] not in known],
                   balanced=stress)
    results = {}
    for key, ids in subsets.items():
        gold = labels([rows[i] for i in ids])
        results[key] = {name:classification_scores(CASES, gold, [values[i] for i in ids])
                        for name, values in predictions.items()}
    if results["balanced"]["end2"]["accuracy"] > ceiling + 1e-12:
        raise ValueError("Impossible score")
    for method in ("end2", "berturk"):
        choices = defaultdict(set)
        for r, p in zip(rows, predictions[method], strict=True):
            choices[r["surface"][-2:] if method == "end2" else r["surface"]].add(p)
        if any(len(v) != 1 for v in choices.values()):
            raise ValueError("Inconsistent isolated predictions")
    gap = sentence_gap(rows, predictions["berturk"], predictions["end2"])
    if not np.isclose(gap["estimate"], results["common"]["berturk"]["macro_f1"] -
                      results["common"]["end2"]["macro_f1"]):
        raise ValueError("Inconsistent contrast")
    return dict(source_sha=TEST_SHA, eligible=len(source), alphabetic=len(eligible), aligned=len(rows),
                regularization=packet["regularization"], balanced_endings=endings, ceiling=ceiling,
                berturk_minus_end2=gap, scores=results)


def generated(rows, cov, folder):
    audit = verify(RUN)
    if audit != read(Path("reports/D015/exploratory.json")):
        raise ValueError("Private D015 results differ from report")
    test = [r for r in rows if r["split"] == "test"]
    idx = np.random.default_rng(SEED).integers(120, size=(REPS, 120))
    result, slices, examples = {}, [], []
    for name, model in audit["metrics"].items():
        if "primary" not in model:
            continue
        pred = read(RUN/(name+"-pred.json"))["primary"]
        gaps = np.asarray(check_panel(test, pred, model["primary"]))
        result[name] = dict(gap=float(gaps.mean()), **interval(gaps[idx].mean(1)))
        encoder = name.split("_")[0]
        cells, seen = defaultdict(Counter), set()
        for r in test:
            i = r["id"]
            attrs = dict(chain=cov[i]["suffix_count"], harmony=cov[i]["harmony"].split("-")[0])
            if encoder in LAYERS:
                attrs["subwords"] = cov[i][encoder]
            actual = r["features"]["Case"]
            error = int(actual != pred[i])
            for k,v in attrs.items():
                group = cells[(r["root_type"], k, v)]
                group["n"] += 1
                group["errors"] += error
            key = r["root_type"], actual, pred[i]
            if error and key not in seen:
                examples.append(dict(model=name, side=key[0], surface=r["surface"], gold=actual,
                                     guess=pred[i], **attrs))
                seen.add(key)
        for (side,field,value), counts in sorted(cells.items()):
            slices.append(dict(model=name, side=side, field=field, value=value, **counts))
    save_csv(folder/"slices.csv", slices)
    save_csv(folder/"errors-private.csv", examples, extras=["subwords"])
    return result


def save_csv(path, rows, extras=()):
    with path.open("x", encoding="utf8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(dict.fromkeys([*rows[0], *extras])), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def pilot(folder):
    data = {r["id"]:r["features"] for r in map(json.loads, (PILOT/"dataset.jsonl").read_bytes().splitlines())}
    tasks = read(PILOT/"pilot_handoff.json")["tasks"]
    support = {}
    for ft, spec in tasks.items():
        support[ft] = {}
        for role, ids in spec["ids"].items():
            counts = Counter(data[i][ft] for i in ids)
            if set(counts) != set(spec["labels"]):
                raise ValueError("Missing class")
            support[ft][role] = dict(counts)
    grouped = defaultdict(list)
    with Path("reports/D014/profiles.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["run_id"] != PILOT.name:
                raise ValueError("Pilot ID mismatch")
            grouped[row["feature"],row["model"],row["layer"]].append(row)
    output = []
    for (ft, model, layer), group in grouped.items():
        if sorted(int(r["seed"]) for r in group) != [13,21,42,87,101]:
            raise ValueError("Missing solver seed")
        values = {k:mean(float(r[k]) for r in group) for k in ["dev_real","test_real","test_nonce","gap"]}
        output.append(dict(feature=ft, model=model, layer=layer, **values,
                           gap_seed_sd=stdev(float(r["gap"]) for r in group)))
    if len(output) != 205:
        raise ValueError("Incomplete profiles")
    save_csv(folder/"pilot-layers.csv", output)
    return support


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("predictions", type=Path)
    cli.add_argument("private_dir", type=Path)
    args = cli.parse_args()
    if Path(".cache").resolve() not in args.private_dir.resolve().parents:
        raise ValueError("Use .cache for the private error examples")
    args.private_dir.mkdir(exist_ok=False)
    rows, cov, _, _ = inputs()
    pilot_support = pilot(args.private_dir)
    paired = generated(rows, cov, args.private_dir)
    scores = corpus(args.predictions, [r for r in rows if r["split"] in ("train","dev")
                                       and r["root_type"] == "real"])
    write(args.private_dir/"results.json", dict(plan=sha256(PLAN), seed=SEED, draws=REPS,
          pilot=PILOT.name, pilot_support=pilot_support, generated=RUN.name,
          paired=paired, test=scores))
