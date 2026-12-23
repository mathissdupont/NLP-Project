"""Fit on real training words and lock the search before evaluating held-out data."""

from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
from time import perf_counter

from ..data.handoff import BASELINES
from ..evaluation.metrics import score_group
from ..experiments import git_state, sha256
from .inputs import load_cache, load_run
from .models import majority, select_classifier


def _save(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(value, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")


def _features(ids, rows, positions, matrix):
    if matrix is None:
        return [rows[i]["surface"] for i in ids]
    return matrix[[positions[i] for i in ids]]


def _fit(plan, task, rows, positions, matrix, settings):
    feature = plan["feature"]
    train, dev = task["ids"]["fit"], task["ids"]["dev_real"]
    labels = task["labels"]
    train_y = [rows[i]["features"][feature] for i in train]
    dev_y = [rows[i]["features"][feature] for i in dev]
    counts = Counter(train_y)
    info = {**plan, "train_support": {v: counts[v] for v in labels}}
    if not train:
        return None, dict(info, skipped="no applicable training examples")
    if plan["model"] == "majority":
        label = majority(labels, train_y)
        return label, dict(info, majority=label)
    if set(train_y) != set(labels) or set(dev_y) != set(labels):
        return None, dict(info, skipped="incomplete fit or dev_real support",
                          missing_dev=sorted(set(labels) - set(dev_y)))
    fitted, selection = select_classifier(
        _features(train, rows, positions, matrix), train_y,
        _features(dev, rows, positions, matrix), dev_y,
        labels, settings, plan["seed"], character=matrix is None,
    )
    return fitted, {**info, **selection}


def _predict(plan, fitted, ids, rows, positions, matrix):
    if not ids:
        return []
    if plan["model"] == "majority":
        predicted = [fitted] * len(ids)
    else:
        predicted = fitted.predict(_features(ids, rows, positions, matrix))
    return [
        dict(plan, example_id=i, pair_id=rows[i]["pair_id"], root_type=rows[i]["root_type"],
             split=rows[i]["split"], condition="root_generalization",
             gold=rows[i]["features"][plan["feature"]], prediction=str(guess))
        for i, guess in zip(ids, predicted, strict=True)
    ]


def evaluate(run: Path, output: Path, cache: Path | None = None):
    started = perf_counter()
    manifest, config, records, handoff = load_run(run)
    layers = {}
    if cache is not None:
        handoff, layers = load_cache(cache, manifest, config, records, handoff)
    matrices = {("berturk", i): layers[i] for i in sorted(layers)}
    score_plans(run, output, manifest, config, records, handoff, matrices, started,
                "pilot_with_cache" if cache else "baselines_only", sha256(cache) if cache else None)


def score_plans(run, output, manifest, config, records, handoff, matrices, started, scope, cache_digest):
    """Run each baseline once and every encoder layer on the same ordered IDs."""
    rows = {r["id"]: r for r in records}
    positions = {i: j for j, i in enumerate(handoff["cache_ids"])}
    models = [(name, None) for name in BASELINES] + list(matrices)
    output.mkdir(parents=True, exist_ok=False)
    _save(output / "retained.json", handoff)
    selected, jobs = [], []
    for feature, task in handoff["tasks"].items():
        for seed in config["experiment"]["seeds"]:
            for model, layer in models:
                plan = dict(run_id=manifest["run_id"], feature=feature, model=model,
                            layer=layer, seed=seed)
                fitted, info = _fit(plan, task, rows, positions, matrices.get((model, layer)), config["probe"])
                selected.append(info)
                if fitted is not None:
                    jobs.append((plan, fitted))
    _save(output / "selection.json", selected)

    results = []
    with (output / "predictions.jsonl").open("x", encoding="utf-8", newline="\n") as out:
        for plan, fitted in jobs:
            task = handoff["tasks"][plan["feature"]]
            groups = {}
            for group in ("dev_real", "dev_nonce", "test_real", "test_nonce"):
                predictions = _predict(plan, fitted, task["ids"][group], rows, positions,
                                       matrices.get((plan["model"], plan["layer"])))
                groups[group] = score_group(handoff, records, predictions, group=group, **plan)
                for p in predictions:
                    print(json.dumps(p, ensure_ascii=False), file=out)
            real, nonce = (groups["test_" + side]["macro_f1"] for side in ("real", "nonce"))
            gap = None if real is None or nonce is None else real - nonce
            results.append(dict(plan, groups=groups, test_macro_f1_gap=gap))
    _save(output / "metrics.json", results)
    artifacts = ("retained.json", "selection.json", "predictions.jsonl", "metrics.json")
    _save(output / "evaluation.json", {
        "run_id": manifest["run_id"], "status": "partial" if len(jobs) < len(selected) else "scored",
        "scope": scope,
        "manifest_sha256": sha256(run / "manifest.json"),
        "cache_sha256": cache_digest,
        "artifacts": {name: sha256(output / name) for name in artifacts},
        "code": git_state(Path(__file__).resolve().parent),
        "packages": {pkg: version(pkg) for pkg in ("numpy", "scikit-learn", "scipy")},
        "elapsed_seconds": perf_counter() - started,
    })
