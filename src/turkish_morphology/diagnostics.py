"""Secondary controls for D014. Keep separate from the five-seed transfer analysis."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data.handoff import BASELINES
from .evaluation.metrics import classification_scores
from .experiments import sha256
from .matrix import CHECKPOINTS
from .probing.inputs import load_run, read_json
from .probing.models import majority, select_classifier
from .representations.extraction import cache_identity, read_cache

DEV = {"PL/DAT", "PL/ABL", "POSS_1SG/ACC", "POSS_2PL/GEN", "PL/POSS_1PL/LOC", "POSS_3SG"}
TEST = {"PL/LOC", "POSS_1PL/ABL", "PL/POSS_1SG/GEN", "POSS_3SG/DAT", "POSS_2SG/LOC",
        "PL/POSS_2PL/ACC", "PL/POSS_1PL"}


def composition(records):
    def bundle(r):
        return "/".join(r["morphemes"])
    train = {bundle(r) for r in records if r["split"] == "train" and r["root_type"] == "real"}
    train -= DEV | TEST
    groups = dict(train=train, dev=DEV, test=TEST)
    keep = [r for r in records if bundle(r) in groups[r["split"]]]
    seen = {m for r in keep if r["split"] == "train" and r["root_type"] == "real"
            for m in r["morphemes"]}
    if DEV & TEST or any(set(r["morphemes"]) - seen for r in keep):
        raise ValueError("Unsupported or overlapping composition targets")
    for split, expected in groups.items():
        if {bundle(r) for r in keep if r["split"] == split} != expected:
            raise ValueError(f"Missing bundles in {split}")
    return {r["id"] for r in keep}


def dump(path, obj):
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False, allow_nan=False, indent=2)


def score(handoff, rows, settings, model, matrix, holdout=None):
    result = []
    for feature, task in handoff["tasks"].items():
        labels = task["labels"]
        groups = {g: [i for i in ids if holdout is None or i in holdout]
                  for g, ids in task["ids"].items()}
        def features(group):
            ids = groups[group]
            if matrix is None:
                return [rows[i]["surface"] for i in ids]
            return np.stack([matrix[i] for i in ids])
        gold = {g: [rows[i]["features"][feature] for i in ids] for g, ids in groups.items()}
        if any(set(y) != set(labels) for y in gold.values()):
            raise ValueError(f"Incomplete diagnostic support for {feature}")
        entry = dict(model=model, feature=feature, seed=42, n_fit=len(gold["fit"]), groups={})
        if model == "majority":
            mode = majority(labels, gold["fit"])
        else:
            clf, selection = select_classifier(features("fit"), gold["fit"], features("dev_real"),
                                               gold["dev_real"], labels, settings, 42,
                                               character=model == "char_ngram")
            entry["selection"] = selection
        for g in ("dev_real", "test_real", "test_nonce"):
            pred = [mode]*len(gold[g]) if model == "majority" else clf.predict(features(g)).tolist()
            entry["groups"][g] = dict(classification_scores(labels, gold[g], pred),
                                      ids=groups[g], prediction=pred)
        result.append(entry)
    return result


def repeat_types(handoff, rows, matrix, model):
    # Separate resubstitution diagnostic on real fit words only. No held-out IDs.
    result = []
    for feature, task in handoff["tasks"].items():
        ids = task["ids"]["fit"]
        gold = np.array([rows[i]["features"][feature] for i in ids])
        x = np.stack([matrix[i] for i in ids])
        if len({rows[i]["surface"] for i in ids}) != len(ids):
            raise ValueError("Duplicate types")
        for kind, y in (("linguistic", gold), ("shuffled", np.random.default_rng(42).permutation(gold))):
            clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, random_state=42))
            pred = clf.fit(x, y).predict(x)
            result.append(dict(model=model, feature=feature, kind=kind, seed=42, overlap=1.,
                               fit_ids=ids, assigned=y.tolist(), prediction=pred.tolist(),
                               majority_accuracy=max(np.unique(y, return_counts=True)[1]).item()/len(y),
                               accuracy=float(np.mean(y == pred))))
    return result


def final_layer(model, tokenizer, examples, torch):
    """Reuse checked token IDs and offsets, pool three ways in one forward pass."""
    model.requires_grad_(False)
    model.eval()
    pooled = {"first12": {}, "last12": {}, "mean12": {}}
    with torch.inference_mode():
        for i in range(0, len(examples), 32):
            chunk = examples[i:i+32]
            inputs = tokenizer.pad([{"input_ids": x["input_ids"], "attention_mask": x["attention_mask"]}
                                    for x in chunk], padding=True, return_tensors="pt")
            hidden = model(**inputs, return_dict=True).last_hidden_state.numpy()
            if not np.isfinite(hidden).all():
                raise ValueError("Non-finite control representations")
            for j, row in enumerate(chunk):
                v = hidden[j, row["target_positions"]]
                pooled["first12"][row["id"]] = v[0]
                pooled["last12"][row["id"]] = v[-1]
                pooled["mean12"][row["id"]] = v.mean(axis=0)
    return pooled


def run_controls(run):
    from transformers import AutoModel, AutoTokenizer, AutoConfig
    import torch
    start = perf_counter()
    manifest, cfg, records, handoff = load_run(run)
    if cfg["experiment"]["name"] != "d014-expanded-pilot":
        raise ValueError("D014 only")
    rows = {r["id"]: r for r in records}
    holdout = composition(records)
    out = run / "diagnostics"
    out.mkdir()
    dump(out / "design.json", dict(run_id=run.name, inputs=manifest["inputs"], seed=42,
                                  dev=sorted(DEV), test=sorted(TEST), retained=sorted(holdout),
                                  script_sha256=sha256(Path(__file__))))
    def assess(name, mat, composition_task=False):
        return score(handoff, rows, cfg["probe"], name, mat, holdout if composition_task else None)
    comp = [row for b in BASELINES for row in assess(b, None, True)]
    controls, repeated = [], []
    for spec in manifest["models"]:
        name = spec["name"]
        print(name, flush=True)
        if CHECKPOINTS[name] != spec["checkpoint"]:
            raise ValueError("Unexpected model")
        identity = cache_identity(run/"config.toml", run/"dataset.jsonl", run/"sources.json",
                                  model_name=name, device="cpu", staging=False)
        vectors, examples, meta = read_cache(run/name, expected_identity=identity, expected_ids=list(rows))
        if examples["excluded"]:
            raise ValueError("These controls require complete shared alignment")
        def keyed(arr):
            return dict(zip(meta["ids"], arr, strict=True))
        lengths = {r["id"]: [r["character_count"], r["subword_count"],
                               r["subword_count"]/r["character_count"]] for r in examples["accepted"]}
        controls.extend(assess(name+"/lengths", lengths))
        last = keyed(vectors[:, 12, :])
        repeated.extend(repeat_types(handoff, rows, last, name))
        controls.extend(assess(name+"/mean12", last))
        for layer in range(13):
            comp.extend(assess(f"{name}/{layer}", keyed(vectors[:, layer, :]), True))
        kwargs = dict(revision=spec["revision"], local_files_only=True)
        tok = AutoTokenizer.from_pretrained(spec["checkpoint"], use_fast=True, **kwargs)
        torch.manual_seed(42)
        model = AutoModel.from_config(AutoConfig.from_pretrained(spec["checkpoint"], **kwargs))
        random_vectors = final_layer(model, tok, examples["accepted"], torch)
        controls.extend(assess(name+"/random12", random_vectors["mean12"]))
        del model, random_vectors
        model = AutoModel.from_pretrained(spec["checkpoint"], use_safetensors=True, **kwargs)
        pooled = final_layer(model, tok, examples["accepted"], torch)
        if not np.allclose(np.stack(list(pooled["mean12"].values())), vectors[:, 12, :],
                           atol=2e-4, rtol=1e-4):
            raise ValueError("Mean pooling replay failed")
        for variant in ("first12", "last12"):
            controls.extend(assess(name+"/"+variant, pooled[variant]))
        dump(out / (name+".json"), dict(controls=[x for x in controls if x["model"].startswith(name)],
                                        composition=[x for x in comp if x["model"].startswith(name)]))
        del model, pooled, vectors, last
    for filename, data in (("controls", controls), ("type-overlap", repeated), ("composition", comp)):
        dump(out / (filename+".json"), data)
    dump(out / "completed.json", dict(run_id=run.name, seconds=perf_counter()-start,
         files={p.name: sha256(p) for p in out.glob("*.json")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    run_controls(parser.parse_args().directory)
