"""Post hoc D014 check. Match test IDs, label counts, layer and C. Never use new roots."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import mean, stdev

import numpy as np

from ..data.nominal import CASES
from ..diagnostics import TEST, composition
from ..evaluation.metrics import classification_scores
from ..experiments import sha256
from ..probing.inputs import load_run
from ..probing.models import select_classifier
from .inventory import read


def recheck(run):
    manifest, config, records, original = load_run(run)
    if manifest["run_id"] != "20261221T150517354489Z-24a78dd6":
        raise ValueError("Historical D014 only")
    retained = composition(records)
    rows = {r["id"]:r for r in records}
    task = original["tasks"]["Case"]
    pool = task["ids"]["fit"]
    withheld = [i for i in pool if i in retained]
    dev = [i for i in task["ids"]["dev_real"] if i in retained]
    test = [i for i in task["ids"]["test_nonce"] if i in retained]

    def y(ids):
        return [rows[i]["features"]["Case"] for i in ids]

    def patterns(ids):
        return {"/".join(rows[i]["morphemes"]) for i in ids}

    if len(test) != 20 or patterns(test) != TEST or patterns(withheld) & TEST:
        raise ValueError("Invalid historical holdout")
    candidates = {k:[i for i in pool if rows[i]["features"]["Case"]==k] for k in CASES}
    support = Counter(y(withheld))
    rng = np.random.default_rng(4821)
    draws = []
    for _ in range(2000):
        draw = [i for k in CASES for i in rng.choice(candidates[k],size=support[k],replace=False).tolist()]
        if TEST <= patterns(draw):
            draws.append(draw)
        if len(draws) == 20:
            break
    if len(draws)!=20 or any(Counter(y(x)) != support for x in draws):
        raise ValueError("No matched training draws")
    design = dict(run_id=run.name, post_hoc=True, test=len(test), training=len(withheld),
                  counts=support, sampling_seed=4821, repetitions=len(draws),
                  draws_sha256=hashlib.sha256(json.dumps(draws).encode()).hexdigest(),
                  results={})
    selected = read(run/"scores/selection.json")
    for model, layer, alternate in (("char_ngram",None,True), ("char_ngram",None,False),
                                    ("berturk",2,False),("mbert",5,False),("xlmr",1,False)):
        chosen = next(x for x in selected if x["feature"]=="Case" and x["model"]==model
                      and x["layer"]==layer and x["seed"]==42)
        c = chosen["selected_c"]
        if alternate:
            c = next(t["selection"]["selected_c"] for t in read(run/"diagnostics/composition.json")
                     if t["model"] == model and t["feature"] == "Case")
        settings = dict(config["probe"],regularization_c=[c])
        if layer is not None:
            path = run/model
            meta = read(path/"manifest.json")
            if (sha256(path/"manifest.json") != read(run/"encoders.json")[model]
                    or meta["ids"] != list(rows) or sha256(path/"vectors.npy") != meta["files"]["vectors.npy"]):
                raise ValueError("Unverified cache")
            data = np.load(path/"vectors.npy",allow_pickle=False)[:,layer,:]
            pos = {i:j for j,i in enumerate(meta["ids"])}
        def x(ids):
            if layer is None:
                return [rows[i]["surface"] for i in ids]
            return data[[pos[i] for i in ids]]
        def metric(ids):
            clf,_ = select_classifier(x(ids), y(ids), x(dev), y(dev), task["labels"], settings, 42,
                                      character=layer is None)
            return classification_scores(task["labels"],y(test),clf.predict(x(test)))["macro_f1"]
        unseen = metric(withheld)
        known = [metric(ids) for ids in draws]
        key = model + ("_alternate" if alternate else "")
        design["results"][key] = dict(layer=layer,c=c,known_mean=mean(known),sd_across_draws=stdev(known),
                                        novel=unseen,gap=mean(known)-unseen, draws=known)
    return design


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = recheck(args.run)
    with args.out.open("x",encoding="utf8",newline="\n") as f:
        print(json.dumps(result,indent=2),file=f)
