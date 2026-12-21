"""Exploratory six-fold reanalysis of the completed D014 pilot only."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import mean

from ..data.nominal import CASES
from ..evaluation.metrics import classification_scores
from ..experiments import sha256
from .inventory import digest, read


def folds(rows):
    counts = Counter(r["pair_id"] for r in rows if r["root_type"] == "real")
    if len(counts) != 36:
        raise ValueError("Expected the original 36 pairs")
    order = sorted(counts, key=lambda p: (-counts[p], digest("cv42:" + p)))
    # Balance workload by distributing successive blocks of six in reverse order.
    result = [[] for _ in range(6)]
    for j, pair in enumerate(order):
        block, col = divmod(j, 6)
        result[5-col if block % 2 else col].append(pair)
    return result


def trailing(x):
    # One token per available suffix length. No n-grams from the middle of a word.
    return [x[-n:] for n in range(1, min(4, len(x))+1)]


def analyze(run):
    import numpy as np
    from ..probing.inputs import load_run
    from ..probing.models import select_classifier
    manifest, config, rows, _ = load_run(run)
    if manifest["run_id"] != "20261221T150517354489Z-24a78dd6":
        raise ValueError("Expected D014")
    groups = folds(rows)
    encoders = read(run / "encoders.json")
    results = {}
    for model in ["char_ngram", "suffix", "berturk", "mbert", "xlmr"]:
        print(model, flush=True)
        char = model in ("char_ngram", "suffix")
        if not char:
            path = run / model
            meta = read(path / "manifest.json")
            if (sha256(path/"manifest.json") != encoders[model]
                    or meta["ids"] != [r["id"] for r in rows] or meta["excluded_ids"]
                    or sha256(path/"vectors.npy") != meta["files"]["vectors.npy"]):
                raise ValueError("Unverified vectors")
            matrix = np.load(path/"vectors.npy", mmap_mode="r", allow_pickle=False)
        by_fold = []
        pred = {}
        for j, test in enumerate(groups):
            dev = groups[(j+1) % 6]
            train = [i for i,r in enumerate(rows) if r["pair_id"] not in test+dev and r["root_type"]=="real"]
            tune = [i for i,r in enumerate(rows) if r["pair_id"] in dev and r["root_type"]=="real"]
            target = [i for i,r in enumerate(rows) if r["pair_id"] in test]
            def y(ids):
                return [rows[i]["features"]["Case"] for i in ids]
            def x(ids, layer):
                return [rows[i]["surface"] for i in ids] if char else matrix[ids,layer,:]

            best = None
            for layer in ([None] if char else range(13)):
                clf, info = select_classifier(
                    x(train,layer), y(train), x(tune,layer), y(tune), CASES, config["probe"], 42,
                    character=char, character_analyzer=trailing if model=="suffix" else "char")
                score = max(e["dev_real_macro_f1"] for e in info["search"])
                if best is None or score > best["dev"]:
                    best = dict(dev=score, layer=layer, c=info["selected_c"])
                    fitted = clf
            guesses = fitted.predict(x(target,best["layer"]))
            if set(target) & pred.keys():
                raise ValueError("Repeated evaluation")
            pred.update(zip(target, guesses, strict=True))
            by_fold.append(dict(**best, n_train=len(train), n_dev=len(tune), n_test=len(target)//2))
        if set(pred) != set(range(1632)):
            raise ValueError("Incomplete out-of-fold predictions")
        metrics = {}
        family_accuracy = defaultdict(dict)
        for side in ("real", "nonce"):
            ids = [i for i,r in enumerate(rows) if r["root_type"] == side]
            metrics[side] = classification_scores(CASES, y(ids), [pred[i] for i in ids])
            for pair in sorted({r["pair_id"] for r in rows}):
                part = [i for i in ids if rows[i]["pair_id"] == pair]
                family_accuracy[pair][side] = mean(int(g == pred[i]) for i,g in zip(part,y(part)))
            metrics[side]["mean_family_accuracy"] = mean(m[side] for m in family_accuracy.values())
        results[model] = dict(folds=by_fold, metrics=metrics, family_accuracy=family_accuracy)
        print([(k, v["macro_f1"],v["mean_family_accuracy"]) for k,v in metrics.items()],flush=True)
    return dict(run=run.name, seed=42, held_out=groups, development="next fold cyclically",
                feature="Case", post_hoc=True, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    result = analyze(args.run)
    with args.out.open("x",encoding="utf8",newline="\n") as f:
        print(json.dumps(result, indent=2),file=f)
