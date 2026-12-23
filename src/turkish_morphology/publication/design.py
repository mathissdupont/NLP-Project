"""D014 post hoc checks and sensitivity calculations for the prospective protocol."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean, stdev

from scipy.optimize import brentq
from scipy.stats import nct, t

from ..evaluation.metrics import classification_scores
from ..experiments import sha256
from .inventory import CONFIG, read


def power(n, effect, sd, alpha=.05):
    """Two-sided one-sample t test of independent paired differences."""
    if n < 2 or sd <= 0 or not 0 < alpha < 1:
        raise ValueError("Invalid power parameters")
    crit = t.isf(alpha/2, n-1)
    shift = abs(effect) * n**.5 / sd
    return float(nct.cdf(-crit, n-1, shift) + nct.sf(crit, n-1, shift))


def sensitivity(sd, cfg):
    target, effect = cfg["target_power"], cfg["planning_gap"]
    n = cfg["design"]["test"]
    def prob(k, gap):
        return power(k, gap, sd, cfg["alpha"])
    required = next(k for k in range(2, 5001) if prob(k, effect) >= target)
    return dict(sd=sd, pairs_required=required, power_at_target=prob(n, effect),
                pairs_for_five_points=next(k for k in range(2, 5001) if prob(k, .05) >= target),
                detectable=brentq(lambda x: prob(n, x)-target, 0, 6*sd/n**.5),
                power_at_five_points=prob(n, .05))


def pilot(run):
    scores = run / "scores"
    ev = read(scores / "evaluation.json")
    diag = run / "diagnostics"
    if (ev["status"] != "scored" or ev["run_id"] != run.name or
            sha256(scores/"predictions.jsonl") != ev["artifacts"]["predictions.jsonl"] or
            sha256(diag/"composition.json") != read(diag/"completed.json")["files"]["composition.json"] or
            sha256(scores/"evaluation.json") != read(run/"comparison.json")["evaluation_sha256"]):
        raise ValueError("Pilot integrity failure")
    chosen = {x["model"]:x["layer"] for x in read(run/"comparison.json")["results"]
              if x["feature"]=="Case" and x["model"] != "majority"}
    if chosen["berturk"] != 2:
        raise ValueError("Expected D014 layer 2")
    data = defaultdict(dict)
    with (scores/"predictions.jsonl").open(encoding="utf8") as f:
        for line in f:
            p = json.loads(line)
            m = p["model"]
            if (m in chosen and p["feature"]=="Case" and p["split"]=="test"
                    and p["seed"]==42 and p["layer"]==chosen[m]):
                data[m][p["example_id"]] = p
    labels = ["Nom", "Acc", "Dat", "Loc", "Abl", "Gen"]
    def score(rows):
        result = classification_scores(labels, [r["gold"] for r in rows], [r["prediction"] for r in rows])
        if result["macro_f1"] is None:
            raise ValueError("Missing label in paired score")
        return result["macro_f1"]
    by_family = defaultdict(lambda: defaultdict(list))
    for x in data["berturk"].values():
        by_family[x["pair_id"]][x["root_type"]].append(x)
    gaps = []
    for pair, sides in sorted(by_family.items()):
        real, nonce = [score(sides[k]) for k in ("real", "nonce")]
        gaps.append(dict(pair=pair, n=len(sides["real"]), real=real, nonce=nonce, gap=real-nonce))
    values = [v["gap"] for v in gaps]
    comparison = []
    retained = None
    for m, layer in chosen.items():
        candidates = [x for x in read(diag/"composition.json") if x["feature"]=="Case"
                      and x["model"].split("/")[0]==m]
        fixed = next(x for x in candidates if x["model"]==(m if layer is None else f"{m}/{layer}"))
        tuned = max(candidates, key=lambda x:x["groups"]["dev_real"]["macro_f1"])
        group = fixed["groups"]["test_nonce"]
        ids = group["ids"]
        if retained is None:
            retained = ids
        if ids != retained or ids != tuned["groups"]["test_nonce"]["ids"] or len(set(ids)) != 20:
            raise ValueError("Unequal matched panel")
        original = [data[m][k] for k in ids]
        if any(x["root_type"] != "nonce" for x in original):
            raise ValueError("Expected nonce examples")
        def rescore(item):
            g = item["groups"]["test_nonce"]
            return score([dict(row, prediction=y) for row,y in zip(original,g["prediction"],strict=True)])
        comparison.append(dict(model=m, layer=layer, familiar=score(original),
                               novel_fixed=rescore(fixed), novel_reselected=rescore(tuned)))
    return dict(run=run.name, n=len(gaps), family_gaps=gaps, mean=mean(values),
                sd=stdev(values), matched_20=comparison)


def plan(run):
    cfg = read(CONFIG)
    p = pilot(run)
    return dict(pilot=p, definition="Paired family macro-F1, real minus nonce, BERTurk case layer 2",
                planned=cfg["design"], alpha=cfg["alpha"], effect=cfg["planning_gap"],
                target=cfg["target_power"], planning_sd=cfg["planning_sd"],
                sensitivity=[sensitivity(s,cfg) for s in (.15,.20,.25,p["sd"],.30,.35,.40)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    result = plan(args.run)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("x",encoding="utf8",newline="\n") as f:
        print(json.dumps(result, indent=2),file=f)
