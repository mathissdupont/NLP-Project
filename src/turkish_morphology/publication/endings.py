"""Measure ending overlap and sensitivity to suffix window size on D014 only."""
import argparse
from functools import partial
import json
from pathlib import Path

from .crossfit import folds, trailing
from ..data.nominal import CASES
from ..evaluation.metrics import classification_scores
from ..probing.inputs import load_run
from ..probing.models import select_classifier


def tail(x, width):
    return trailing(x)[:width]


def run_study(run):
    manifest, config, rows, _ = load_run(run)
    if manifest["run_id"] != "20261221T150517354489Z-24a78dd6":
        raise ValueError("Expected D014")
    groups = folds(rows)
    pairs = {}
    for r in rows:
        key = (r["pair_id"], tuple(r["morphemes"]))
        pairs.setdefault(key, {})[r["root_type"]] = r
    if len(pairs) != 816 or any(set(p) != {"real", "nonce"} for p in pairs.values()):
        raise ValueError("Incomplete pairs")
    report = []
    for width in range(1, 5):
        def fit(train, dev, held):
            def get(data, attr):
                if attr == "y":
                    return [r["features"]["Case"] for r in data]
                return [r["surface"] for r in data]
            clf, selection = select_classifier(
                get(train, "x"), get(train, "y"), get(dev, "x"), get(dev, "y"),
                CASES, config["probe"], 42, character=True,
                character_analyzer=partial(tail, width=width))
            return {r["id"]: guess for r,guess in zip(held, clf.predict(get(held, "x")), strict=True)}, selection["selected_c"]

        def score(pred):
            metrics = {}
            for side in ("real","nonce"):
                targets = [r for r in rows if r["root_type"] == side and r["id"] in pred]
                metrics[side] = classification_scores(
                    CASES, [r["features"]["Case"] for r in targets], [pred[r["id"]] for r in targets])
            return metrics

        pred, cs = {}, []
        for i, held in enumerate(groups):
            dev = groups[(i+1) % 6]
            out, c = fit([r for r in rows if r["root_type"]=="real" and r["pair_id"] not in dev+held],
                         [r for r in rows if r["root_type"]=="real" and r["pair_id"] in dev],
                         [r for r in rows if r["pair_id"] in held])
            pred.update(out)
            cs.append(c)
        fixed, picked = fit([r for r in rows if r["root_type"]=="real" and r["split"]=="train"],
                            [r for r in rows if r["root_type"]=="real" and r["split"]=="dev"],
                            [r for r in rows if r["split"]=="test"])
        same = sum(p["real"]["surface"][-width:]==p["nonce"]["surface"][-width:] for p in pairs.values())
        agree = sum(pred[p["real"]["id"]]==pred[p["nonce"]["id"]] for p in pairs.values())
        report.append(dict(width=width, identical=same, prediction_agreement=agree,
                           crossfit=score(pred), fold_c=cs, original=score(fixed), original_c=picked))
    return dict(run=run.name, post_hoc=True, results=report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    result = run_study(args.run)
    with args.out.open("x",encoding="utf8",newline="\n") as f:
        print(json.dumps(result,indent=2),file=f)
