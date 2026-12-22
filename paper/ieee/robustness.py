"""Resample families conditional on the observed out-of-fold predictions."""
import json
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[2] / "reports/D015"
results = json.loads((root/"crossfit.json").read_text())["results"]
pairs = sorted(results["suffix"]["family_accuracy"])
assert len(pairs) == 36
rng = np.random.default_rng(42)
draws = rng.integers(len(pairs), size=(10000, len(pairs)))


def describe(delta):
    samples = delta[draws].mean(axis=1)
    lo, hi = np.quantile(samples, [.025, .975])
    return dict(mean=float(np.mean(delta)), low=float(lo), high=float(hi),
                positive=int((delta>0).sum()), negative=int((delta<0).sum()))


def column(model, side):
    vals = results[model]["family_accuracy"]
    if set(vals) != set(pairs):
        raise ValueError("Mismatched families")
    return np.array([vals[p][side] for p in pairs])


report = {}
for model in results:
    nonce = column(model, "nonce")
    report[model] = {
        "real_minus_nonce":describe(column(model,"real") - nonce),
        "right_edge_minus_model_nonce":describe(column("suffix","nonce") - nonce),
    }
with (root/"conditional.json").open("w", encoding="utf8", newline="\n") as out:
    print(json.dumps(dict(draws=len(draws), seed=42, results=report), indent=2), file=out)
