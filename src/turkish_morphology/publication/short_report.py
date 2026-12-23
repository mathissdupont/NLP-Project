"""Recompute aggregate results from the held-out prediction files and check row coverage."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import math
from statistics import mean

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score
from .short_run import CASES, LAYERS, FIXED, inputs, read, sha256, write


def check_panel(rows, predictions, metrics):
    if predictions.keys() != {r["id"] for r in rows}:
        raise ValueError("Unexpected test IDs")
    if not set(predictions.values()) <= set(CASES):
        raise ValueError("Unexpected label")
    by_pair = defaultdict(dict)
    for side in ("real","nonce"):
        selected = [r for r in rows if r["root_type"]==side]
        gold = [r["features"]["Case"] for r in selected]
        guesses = [predictions[r["id"]] for r in selected]
        cm = confusion_matrix(gold, guesses, labels=CASES)
        ref = metrics[side]
        if not (cm.tolist()==ref["confusion_matrix"] and
                math.isclose(f1_score(gold,guesses,average="macro"),ref["macro_f1"])):
            raise ValueError("Inconsistent pooled metrics")
        cells = defaultdict(lambda: np.zeros((6,6),dtype=int))
        for r,g,h in zip(selected,gold,guesses,strict=True):
            cells[r["pair_id"]][CASES.index(g),CASES.index(h)]+=1
        if len(cells)!=120:
            raise ValueError("Missing family")
        for p,m in cells.items():
            if not (m.sum(1)==len(selected)//720).all():
                raise ValueError("Inconsistent family support")
            by_pair[p][side]=float(np.mean(2*m.diagonal()/(m.sum(0)+m.sum(1))))
        if not math.isclose(mean(v[side] for v in by_pair.values()),ref["family_f1"]):
            raise ValueError("Inconsistent family metrics")
    return [v["real"]-v["nonce"] for v in by_pair.values()]


def overlap(test):
    pairs = defaultdict(dict)
    for row in test:
        pairs[row["pair_id"],tuple(row["morphemes"])][row["root_type"]]=row["surface"]
    return dict(n=len(pairs), same_end=[sum(x["real"][-k:]==x["nonce"][-k:] for x in pairs.values())
                                        for k in range(1,5)])


def verify(path):
    rows,cov,meta,stack=inputs()
    if meta!=read(path/"split.json"):
        raise ValueError("Wrong data or review scope")
    test=[r for r in rows if r["split"]=="test"]
    cross=[r for r in test if r["panel"]!="N"]
    metrics={}
    diagnostics={}
    for m in ["majority","char","char10","end2","end4",*LAYERS,*(x+"_last" for x in LAYERS)]:
        results=read(path/(m+"-metrics.json"))
        pred=read(path/(m+"-pred.json"))
        if m!="char10":
            gaps=check_panel(test,pred["primary"],results["primary"])
            if not math.isclose(mean(gaps),results["gap"]["gap"],abs_tol=1e-12):
                raise ValueError("Inconsistent paired estimate")
            errors = Counter()
            for r in test:
                if r["root_type"]=="nonce" and r["features"]["Case"]!=pred["primary"][r["id"]]:
                    errors["total"]+=1
                    if not r["morphemes"]:
                        errors["bare"]+=1
            diagnostics[m]=dict(errors)
        if m in FIXED:
            for cond in ("seen","held"):
                check_panel(cross,pred[cond],results["cross"][cond])
        metrics[m]=results
    endings=defaultdict(set)
    for r in cross:
        if r["root_type"]=="nonce":
            endings[r["surface"][-2:]].add(r["features"]["Case"])
    return dict(scope=meta["scope"],release=False,review=meta["review"],seed=meta["seed"],
                roles={s:len(ids) for s,ids in meta["roles"].items()},
                n_excluded=len(meta["excluded"]),n_reserve=len(meta["reserve"]),
                selected_audited_pairs=meta["selected_audited_pairs"],
                selected_audited_forms=meta["selected_audited_forms"],
                layers=LAYERS,models=stack["models"],solver=meta["solver"],test=overlap(test),
                cross=overlap(cross),distinct_nonce_bigrams_cross=len(endings),
                ambiguous_nonce_bigrams_cross=sum(len(v)>1 for v in endings.values()),
                nonce_errors=diagnostics,metrics=metrics)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("path",type=Path)
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    write(args.out,verify(args.path))
