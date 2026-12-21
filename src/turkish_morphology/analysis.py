"""Recheck predictions and estimate paired transfer gaps across held-out families."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import numpy as np

from .data.pilot import stratum
from .evaluation.metrics import score_group
from .experiments import sha256
from .matrix import CHECKPOINTS, summary
from .probing.inputs import load_run, read_json


def bootstrap(counts, draws):
    """Counts have axes seed, side, family, gold, prediction."""
    aggregate = np.einsum("df,bsfij->dbsij", draws, counts, optimize=True)
    valid = (aggregate.sum(axis=-1) > 0).all(axis=(1, 2, 3))
    matrices = aggregate[valid]
    if not len(matrices):
        return dict(valid=0, missing=len(valid), low=None, high=None)
    scores = (2*np.diagonal(matrices, axis1=-2, axis2=-1) /
              (matrices.sum(axis=-1)+matrices.sum(axis=-2))).mean(axis=(1, 3))
    low, high = np.quantile(scores[:, 0] - scores[:, 1], [.025, .975])
    return dict(valid=int(valid.sum()), missing=int((~valid).sum()), low=float(low), high=float(high))


def write_csv(path, rows):
    with path.open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def analyze(run):
    manifest, cfg, records, _ = load_run(run)
    scores = run / "scores"
    ev = read_json(scores / "evaluation.json")
    cmp = read_json(run / "comparison.json")
    if (ev["status"] != "scored" or cmp["evaluation_sha256"] != sha256(scores / "evaluation.json")
            or ev["manifest_sha256"] != sha256(run / "manifest.json")
            or ev["cache_sha256"] != sha256(run / "encoders.json")):
        raise ValueError("Incomplete or mismatched evaluation")
    for name, digest in ev["artifacts"].items():
        if sha256(scores / name) != digest:
            raise ValueError(f"Changed score artifact {name}")
    handoff = read_json(scores / "retained.json")
    seeds = cfg["experiment"]["seeds"]
    metrics = read_json(scores / "metrics.json")
    selected = summary(metrics, cfg["experiment"]["targets"], seeds)
    if selected != cmp["results"]:
        raise ValueError("Layer selection changed")
    ids = {r["id"]: r for r in records}
    lengths, fragments = {}, []
    for model, digest in read_json(run / "encoders.json").items():
        if sha256(run/model/"manifest.json") != digest:
            raise ValueError("Changed representation manifest")
        path = run/model/"examples.json"
        if sha256(path) != read_json(run/model/"manifest.json")["files"]["examples.json"]:
            raise ValueError("Changed subword counts")
        lengths[model] = {r["id"]: r["subword_count"] for r in read_json(path)["accepted"]}
        for g in ("test_real", "test_nonce"):
            values = [lengths[model][i] for i in handoff["tasks"]["Case"]["ids"][g]]
            fragments.append(dict(model=model, group=g, n=len(values), mean=float(np.mean(values)),
                                  median=float(np.median(values)), maximum=max(values)))
    families = sorted({r["pair_id"] for r in records if r["split"] == "test"})
    n = len(families)
    draws = np.random.default_rng(42).multinomial(n, [1/n]*n, size=2000)
    keep = {(r["model"], r["feature"], r["layer"]) for r in selected}
    counts, errors, profiles = {}, [], []
    slices = defaultdict(lambda: [0, 0])
    total = 0
    with (scores / "predictions.jsonl").open(encoding="utf8") as predictions:
        for row in metrics:
            plan = {k: row[k] for k in ("run_id", "model", "feature", "layer", "seed")}
            m, ft, layer, seed = (row[k] for k in ("model", "feature", "layer", "seed"))
            if plan["run_id"] != manifest["run_id"]:
                raise ValueError("Wrong experiment")
            task = handoff["tasks"][ft]
            labels = task["labels"]
            profile = dict(plan)
            for group in ("dev_real", "dev_nonce", "test_real", "test_nonce"):
                chunk = [json.loads(next(predictions)) for _ in task["ids"][group]]
                total += len(chunk)
                score = score_group(handoff, records, chunk, group=group, **plan)
                if score != row["groups"][group]:
                    raise ValueError("Stored score mismatch")
                profile[group] = score["macro_f1"]
                if group.startswith("dev") or (m, ft, layer) not in keep:
                    continue
                key = (m, ft)
                if key not in counts:
                    counts[key] = np.zeros((len(seeds), 2, n, len(labels), len(labels)), dtype=np.int64)
                for p in chunk:
                    i = p["example_id"]
                    r = ids[i]
                    gold, guess = p["gold"], p["prediction"]
                    counts[key][seeds.index(seed), int(group=="test_nonce"), families.index(p["pair_id"]),
                                labels.index(gold), labels.index(guess)] += 1
                    if seed == 42 and m in CHECKPOINTS:
                        attributes = dict(chain=len(r["morphemes"]), subwords=lengths[m][i],
                                          harmony=stratum(r["root"]).split("-")[0])
                        for name, val in attributes.items():
                            stats = slices[m, ft, group, name, val]
                            stats[0] += 1
                            stats[1] += int(gold != guess)
                        if gold != guess:
                            errors.append(dict(model=m, feature=ft, group=group, layer=layer,
                                               surface=r["surface"], gold=gold, prediction=guess, **attributes))
            profile["gap"] = profile["test_real"] - profile["test_nonce"]
            profiles.append(profile)
        if next(predictions, None) is not None:
            raise ValueError("Extra predictions")
    for item in selected:
        key = item["model"], item["feature"]
        gaps = [r["gap"] for r in profiles if (r["model"], r["feature"]) == key
                and r["layer"] == item["layer"]]
        item.update(bootstrap(counts[key], draws), seed_sd=float(np.std(gaps, ddof=1)))
    out = run / "analysis"
    out.mkdir()
    write_csv(out/"profiles.csv", profiles)
    write_csv(out/"paired.csv", selected)
    write_csv(out/"fragmentation.csv", fragments)
    if errors:
        write_csv(out/"errors-42.csv", errors)
    write_csv(out/"slices-42.csv", [dict(model=k[0], feature=k[1], group=k[2], dimension=k[3],
              value=k[4], n=v[0], errors=v[1]) for k, v in slices.items()])
    info = dict(run_id=run.name, families=families, bootstrap_seed=42, draws=len(draws),
                predictions=total, results=selected, fragmentation=fragments,
                script=sha256(Path(__file__)), files={p.name: sha256(p) for p in out.glob("*.csv")})
    (out / "audit.json").write_text(json.dumps(info, indent=2), encoding="utf8")
    print(total, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    analyze(parser.parse_args().directory)
