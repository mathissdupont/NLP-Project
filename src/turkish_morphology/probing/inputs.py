"""Read and authenticate the prepared pilot and optional BERTurk cache."""

from io import BytesIO
import hashlib
import json
from pathlib import Path

import numpy as np

from ..config import load_config, require_pinned_models
from ..data.handoff import apply_exclusions, check_layer, pilot_handoff
from ..data.validation import load_jsonl, validate_records
from ..experiments import sha256


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_run(run: Path):
    manifest = read_json(run / "manifest.json")
    if manifest["status"] != "prepared" or manifest["run_id"] != run.name:
        raise ValueError("Expected a prepared pilot directory with the original run ID")
    paths = {"config": "config.toml", "sources": "sources.json", "dataset": "dataset.jsonl",
             "pilot_handoff": "pilot_handoff.json"}
    for key, name in paths.items():
        entry = manifest["inputs"].get(key)
        if not entry or entry["file"] != name or entry["sha256"] != sha256(run / name):
            raise ValueError(f"Missing or changed prepared input: {key}")
    config = load_config(run / "config.toml")
    require_pinned_models(config)
    if config["experiment"]["stage"] != "pilot" or config["data"]["condition"] != "root_generalization":
        raise ValueError("Only root-generalization pilots can be scored")
    records = load_jsonl(run / "dataset.jsonl")
    report = validate_records(records, release=True, sources=read_json(run / "sources.json"))
    if not report.valid:
        raise ValueError("\n".join(report.errors))
    original = pilot_handoff(records, config["experiment"]["targets"])
    if original != read_json(run / "pilot_handoff.json"):
        raise ValueError("Handoff does not match validated dataset")
    return manifest, config, records, original


def load_cache(path, manifest, config, records, original):
    index = read_json(path)
    models = [m for m in config["models"] if m["enabled"]]
    if (len(models) != 1 or models[0]["name"] != "berturk"
            or models[0]["checkpoint"] != "dbmdz/bert-base-turkish-cased"):
        raise ValueError("Pilot cache expects the BERTurk base checkpoint alone")
    model = models[0]
    expected = {
        "checkpoint": model["checkpoint"], "revision": model["revision"],
        "tokenizer_revision": model["revision"], "pooling": config["representation"]["pooling"],
        "inputs": {k: v["sha256"] for k, v in manifest["inputs"].items()},
    }
    for field, value in expected.items():
        if index.get(field) != value:
            raise ValueError(f"Cache mismatch: {field}")
    if config["representation"]["layers"] != "all_including_embeddings":
        raise ValueError("Pilot requires all encoder layers and embeddings")
    handoff = apply_exclusions(original, records, index["failures"])
    layers = {}
    for entry in index["layers"]:
        layer = entry["layer"]
        if type(layer) is not int or layer not in range(13) or layer in layers:
            raise ValueError("Invalid or repeated BERTurk layer")
        # Validate the exact bytes used, with no pickled Python objects.
        blob = (path.parent / entry["file"]).read_bytes()
        if hashlib.sha256(blob).hexdigest() != entry["sha256"]:
            raise ValueError(f"Layer {layer} checksum mismatch")
        matrix = np.load(BytesIO(blob), allow_pickle=False)
        if not isinstance(matrix, np.ndarray):
            raise ValueError("Expected a single .npy array per layer")
        check_layer(handoff, entry["ids"], matrix, hidden_size=768)
        layers[layer] = matrix
    if set(layers) != set(range(13)):
        raise ValueError("Expected BERTurk layers 0 through 12")
    return handoff, layers
