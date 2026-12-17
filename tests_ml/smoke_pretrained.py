"""Explicit cached BERTurk audit; not included in unittest discovery."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

from turkish_morphology.config import load_config
from turkish_morphology.data.validation import load_jsonl
from turkish_morphology.experiments import sha256
from turkish_morphology.representations.extraction import cache_identity, extract_vectors, read_cache


def weight_digest(model):
    digest = hashlib.sha256()
    for name, tensor in model.state_dict().items():
        digest.update(name.encode())
        digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    directory = args.cache
    config_path, dataset_path, sources_path = (directory / name for name in ("config.toml", "dataset.jsonl", "sources.json"))
    identity = cache_identity(config_path, dataset_path, sources_path, model_name="berturk", device="cpu", staging=True)
    records = load_jsonl(dataset_path)
    cached, _, manifest = read_cache(directory, expected_identity=identity, expected_ids=[r["id"] for r in records])
    config = load_config(config_path)
    selected = identity["model"]
    kwargs = {"revision": selected["revision"], "local_files_only": True}
    tokenizer = AutoTokenizer.from_pretrained(selected["checkpoint"], use_fast=True, **kwargs)
    model = AutoModel.from_pretrained(selected["checkpoint"], use_safetensors=True, **kwargs)
    before = weight_digest(model)
    results = {}
    for pooling in ("mean", "first", "last"):
        vectors, accepted, excluded = extract_vectors(records, tokenizer, model,
            pooling=pooling, batch_size=2, max_length=config["representation"]["max_length"], device="cpu")
        assert not excluded and [r["id"] for r in accepted] == manifest["ids"]
        # Independent single-word BERT reference: CLS is first, SEP is last.
        references = []
        with torch.inference_mode():
            for record in records:
                encoded = tokenizer(record["surface"], return_tensors="pt", truncation=False)
                states = model(**encoded, output_hidden_states=True).hidden_states
                row = []
                for hidden in states:
                    target = hidden[0, 1:-1]
                    row.append(target.mean(0) if pooling == "mean" else target[0 if pooling == "first" else -1])
                references.append(torch.stack(row).numpy())
        reference = np.stack(references)
        np.testing.assert_allclose(vectors, reference, rtol=1e-4, atol=1e-5)
        if pooling == "mean":
            np.testing.assert_allclose(cached, vectors, rtol=1e-4, atol=1e-5)
        results[pooling] = {"shape": list(vectors.shape), "max_abs_reference_error": float(np.max(np.abs(vectors-reference)))}
    after = weight_digest(model)
    assert before == after and not model.training
    assert all(not p.requires_grad and p.grad is None for p in model.parameters())
    report = {"status": "passed", "cache_manifest_sha256": sha256(directory / "manifest.json"),
              "weights_before_sha256": before, "weights_after_sha256": after,
              "all_parameters_frozen": True, "all_gradients_absent": True,
              "eval_mode": True, "checks": results,
              "scope": "Software audit on illustrative, unscreened fixtures; no research score."}
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
