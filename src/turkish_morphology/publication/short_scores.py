"""Frozen-layer and crossed suffix-bundle comparisons for the short audit."""
import argparse
from collections import Counter, defaultdict
from functools import partial
from pathlib import Path
from statistics import mean

import numpy as np

from ..evaluation.metrics import classification_scores
from ..probing.models import select_classifier, majority
from .endings import tail
from .endpoint import case_gap
from .short_run import CASES, LAYERS, FIXED, inputs, read, write, sha256


def panel_scores(rows, indices, predictions):
    result = {}
    for side in ("real","nonce"):
        cells = defaultdict(list)
        for i in indices:
            if rows[i]["root_type"]==side:
                cells[rows[i]["pair_id"]].append(i)
        if len(cells)!=120:
            raise ValueError("Missing test family")
        def score(ids):
            return classification_scores(CASES,[rows[i]["features"]["Case"] for i in ids],
                                         [predictions[i] for i in ids])
        result[side] = score([i for group in cells.values() for i in group])
        result[side]["family_f1"] = mean(score(ids)["macro_f1"] for ids in cells.values())
    return result


def slices(rows, idx, predictions, cov, model):
    stats = defaultdict(Counter)
    for i in idx:
        r = rows[i]
        features = cov[r["id"]]
        for field in ["suffix_count","band",model,model+"_crosses"]:
            bucket = stats[(r["root_type"],field,features[field])]
            bucket["n"] += 1
            bucket["errors"] += int(predictions[i]!=r["features"]["Case"])
    return [dict(side=s, field=k, value=v, n=a["n"], errors=a["errors"])
            for (s,k,v),a in sorted(stats.items())]


def fit_model(path, name, rows, cov, meta, stack):
    test = [i for i,r in enumerate(rows) if r["split"]=="test"]
    dev = [i for i,r in enumerate(rows) if r["split"]=="dev" and r["root_type"]=="real"]
    train = [i for i,r in enumerate(rows) if r["split"]=="train" and r["root_type"]=="real"]
    if (len(train),len(dev),len(test))!=(2880,720,7200):
        raise ValueError("Invalid roles")
    model = name.split("_")[0]
    character = model not in LAYERS
    analyzer = partial(tail, width=int(name[-1])) if name in ("end2","end4") else "char"
    if not character:
        info = read(path/(model+".json"))
        cache = path/(model+".npy")
        if (info["vectors"]!=sha256(cache) or info["split"]!=sha256(path/"split.json")
                or info["layer"]!=LAYERS[model] or info["model"] not in stack["models"]
                or info["pooling"]!=["mean","last"]):
            raise ValueError("Invalid cache identity")
        matrix = np.load(cache,allow_pickle=False)[:,int(name.endswith("_last")),:]
        if matrix.shape!=(len(rows),768) or not np.isfinite(matrix).all():
            raise ValueError("Invalid cache")
    def x(ids):
        return [rows[i]["surface"] for i in ids] if character else matrix[ids]
    def y(ids):
        return [rows[i]["features"]["Case"] for i in ids]
    def fit(ids, target, c=None):
        settings = stack["probe"] if c is None else dict(stack["probe"],regularization_c=[c])
        fitted, info = select_classifier(x(ids), y(ids), x(dev), y(dev), CASES, settings,
                                        meta["solver"], character=character, character_analyzer=analyzer)
        return dict(zip(target, fitted.predict(x(target)).tolist(), strict=True)), info
    output = {}
    private = {}
    if name!="char10":
        if name=="majority":
            pred = dict.fromkeys(test,majority(CASES,y(train)))
        else:
            pred, output["selection"] = fit(train,test)
        private["primary"] = {rows[i]["id"]:v for i,v in pred.items()}
        output["primary"] = panel_scores(rows,test,pred)
        output["gap"] = case_gap([rows[i] for i in test], private["primary"],meta["roles"]["test"])
        if not character:
            output["slices"] = slices(rows,test,pred,cov,model)
    if name in FIXED:
        target = [i for i in test if rows[i]["panel"]!="N"]
        if len(target)!=5760:
            raise ValueError("Incorrect test panel")
        seen, held = {}, {}
        for arm in ("A","B"):
            ids = [i for i in train if rows[i]["panel"] in (arm,"N")]
            if len(ids)!=1728 or set(rows[i]["pair_id"] for i in ids)!=set(meta["roles"]["train"]):
                raise ValueError("Unbalanced training")
            guesses, _ = fit(ids,target,FIXED[name])
            for i,g in guesses.items():
                (seen if rows[i]["panel"]==arm else held)[i] = g
        if set(seen)!=set(held) or len(held)!=len(target):
            raise ValueError("Unmatched crossed comparison")
        output["cross"] = dict(c=FIXED[name], seen=panel_scores(rows,target,seen),
                               held=panel_scores(rows,target,held))
        for k,values in (("seen",seen),("held",held)):
            private[k] = {rows[i]["id"]:v for i,v in values.items()}
    write(path/(name+"-pred.json"),private)
    write(path/(name+"-metrics.json"),output)
    print(name, [round(cell["macro_f1"],5) for cell in output.get("primary",{}).values()],flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("path",type=Path)
    cli.add_argument("names",nargs="+")
    args=cli.parse_args()
    rows, cov, meta, stack=inputs()
    if meta!=read(args.path/"split.json"):
        raise ValueError("Changed split")
    for name in args.names:
        if name not in {*FIXED,"majority",*(m+"_last" for m in LAYERS)}:
            raise ValueError("Unsupported feature set")
        fit_model(args.path,name,rows,cov,meta,stack)
