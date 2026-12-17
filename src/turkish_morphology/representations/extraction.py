"""Opt-in frozen encoder extraction and integrity-checked representation caches."""

from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import sys
from time import perf_counter

from ..config import load_config, require_pinned_models
from ..data.validation import load_jsonl, validate_records
from ..experiments import git_state, sha256
from ..ml_smoke import hardware, memory
from .alignment import AlignmentError, align_word


PACKAGES = ("torch", "transformers", "tokenizers", "huggingface-hub", "numpy", "safetensors", "sentencepiece")


class NoUsableExamples(ValueError):
    def __init__(self, exclusions):
        super().__init__("Every example was excluded; no usable representation cache.")
        self.exclusions = exclusions


def _json_write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def cache_identity(config_path, dataset_path, sources_path, *, model_name, device, staging):
    """Compute the identity a consumer must retain and match before reuse."""
    config = load_config(config_path)
    require_pinned_models(config)
    selected = [m for m in config["models"] if m["name"] == model_name and m["enabled"]]
    if len(selected) != 1:
        raise ValueError("Select exactly one enabled, pinned model.")
    rep = config["representation"]
    if (rep.get("input_mode") != "isolated_word"
            or rep.get("layers") != "all_including_embeddings"
            or rep.get("reject_truncated_words") is not True):
        raise ValueError("Extraction requires isolated words, all layers and truncation rejection.")
    for name in ("batch_size", "max_length"):
        if type(rep.get(name)) is not int or rep[name] < 1:
            raise ValueError(f"representation.{name} must be a positive integer.")
    if device not in {"cpu", "mps", "cuda"}:
        raise ValueError("Explicit cpu, mps or cuda device required.")
    packages = {}
    for name in PACKAGES:
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    # Include implementation bytes so uncommitted changes cannot reuse old caches.
    code_paths = [Path(__file__), Path(__file__).with_name("alignment.py")]
    code_paths += [Path(__file__).parents[1] / p for p in (
        "config.py", "data/validation.py", "data/handoff.py", "experiments.py",
        "resources/nominal_record.schema.json")]
    implementation = hashlib.sha256(b"".join(p.read_bytes() for p in code_paths)).hexdigest()
    return {
        "cache_version": "0.1.0", "implementation_sha256": implementation,
        "inputs": {name: sha256(path) for name, path in (
            ("config", config_path), ("dataset", dataset_path), ("sources", sources_path))},
        "model": selected[0], "tokenizer_revision": selected[0]["revision"],
        "representation": rep, "device": device, "packages": packages,
        "python": sys.version, "validation_mode": "staging" if staging else "release",
        "unknown_policy": "reject", "output_dtype": "float32",
    }


def extract_vectors(records, tokenizer, model, *, pooling, batch_size, max_length, device):
    """Extract [example, layer, hidden] in input order, with explicit exclusions."""
    import numpy as np
    import torch

    if pooling not in {"mean", "first", "last"}:
        raise ValueError("Unknown pooling mode.")
    if type(batch_size) is not int or batch_size < 1 or type(max_length) is not int or max_length < 1:
        raise ValueError("Positive batch_size and max_length required.")
    if not tokenizer.is_fast or tokenizer.padding_side != "right":
        raise ValueError("A fast tokenizer with right padding is required for offsets.")
    ids = [r["id"] for r in records]
    if not records or len(ids) != len(set(ids)):
        raise ValueError("Nonempty records with unique IDs required.")
    if max_length > model.config.max_position_embeddings:
        raise ValueError("max_length exceeds encoder position capacity.")
    if device == "mps" and (os.environ.get("PYTORCH_ENABLE_MPS_FALLBACK") == "1"
                            or not torch.backends.mps.is_available()):
        raise ValueError("MPS unavailable or CPU fallback enabled.")
    if device == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA unavailable.")
    model.requires_grad_(False)
    model.eval()
    model.to(device)
    accepted, excluded, encodings = [], [], []
    for index, record in enumerate(records):
        surface = record["surface"]
        encoded = tokenizer(surface, truncation=False, padding=False,
                            return_offsets_mapping=True, return_special_tokens_mask=True)
        item = {"id": record["id"], "input_index": index, "surface": surface,
                "root_type": record.get("root_type"), "split": record.get("split"),
                "input_ids": encoded["input_ids"],
                "tokens": tokenizer.convert_ids_to_tokens(encoded["input_ids"]),
                "offsets": encoded["offset_mapping"],
                "special_tokens_mask": encoded["special_tokens_mask"],
                "attention_mask": encoded["attention_mask"],
                "character_count": len(surface),
                "unknown_count": sum(token == tokenizer.unk_token_id and not special
                                     for token, special in zip(encoded["input_ids"], encoded["special_tokens_mask"]))}
        try:
            positions = align_word(surface, encoded, unknown_id=tokenizer.unk_token_id,
                                   max_length=max_length)
        except AlignmentError as exc:
            excluded.append({**item, "reason": str(exc)})
            continue
        accepted.append({**item, "target_positions": positions,
                         "subword_count": len(positions), "unknown_count": 0})
        encodings.append({k: encoded[k] for k in tokenizer.model_input_names if k in encoded})
    if not accepted:
        raise NoUsableExamples(excluded)
    expected_layers = model.config.num_hidden_layers + 1
    chunks = []
    with torch.inference_mode():
        for start in range(0, len(accepted), batch_size):
            inputs = tokenizer.pad(encodings[start:start + batch_size], padding=True, return_tensors="pt")
            inputs = {key: value.to(device) for key, value in inputs.items()}
            states = model(**inputs, output_hidden_states=True, return_dict=True).hidden_states
            if states is None or len(states) != expected_layers:
                raise ValueError("Encoder did not return embedding output plus every layer.")
            layers = []
            for hidden in states:
                expected = (*inputs["input_ids"].shape, model.config.hidden_size)
                if tuple(hidden.shape) != expected or hidden.device.type != device:
                    raise ValueError("Unexpected hidden shape/device.")
                if not torch.isfinite(hidden).all().item():
                    raise ValueError("Non-finite encoder state.")
                rows = []
                for row, item in enumerate(accepted[start:start + batch_size]):
                    target = hidden[row, item["target_positions"], :]
                    rows.append(target.mean(0) if pooling == "mean" else target[0 if pooling == "first" else -1])
                layers.append(torch.stack(rows).float().cpu())
            chunks.append(torch.stack(layers, dim=1).numpy())
    vectors = np.concatenate(chunks, axis=0)
    if not np.isfinite(vectors).all():
        raise ValueError("Non-finite pooled vectors.")
    return vectors, accepted, excluded


def extract_cache(config_path, dataset_path, sources_path, output, *, model_name,
                  device="cpu", staging=False, allow_download=False):
    """Create a new cache directory; existing output is never overwritten."""
    identity = cache_identity(config_path, dataset_path, sources_path,
                              model_name=model_name, device=device, staging=staging)
    output.mkdir(parents=True, exist_ok=False)
    started = perf_counter()
    manifest = {"status": "failed", "identity": identity,
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
                "allow_download": allow_download, "hardware": hardware(),
                "code": git_state(config_path.resolve().parent)}
    try:
        for path, name in ((config_path, "config.toml"), (dataset_path, "dataset.jsonl"), (sources_path, "sources.json")):
            (output / name).write_bytes(path.read_bytes())
        snapshot_identity = cache_identity(output / "config.toml", output / "dataset.jsonl", output / "sources.json",
                                           model_name=model_name, device=device, staging=staging)
        if snapshot_identity != identity:
            raise ValueError("Inputs changed during snapshot; retry with stable inputs.")
        records = load_jsonl(output / "dataset.jsonl")
        sources = json.loads((output / "sources.json").read_text(encoding="utf-8-sig"))
        report = validate_records(records, release=not staging, sources=sources)
        if not report.valid:
            raise ValueError("Dataset validation failed:\n" + "\n".join(report.errors))
        # Composition manifests/support auditing is a separate, unfinished work package.
        config = load_config(output / "config.toml")
        if config["data"]["condition"] != "root_generalization":
            raise ValueError("Composition holdouts require a separately audited manifest pipeline.")
        import numpy as np
        import torch
        from transformers import AutoModel, AutoTokenizer

        manifest["memory_before_load"] = memory(torch, device)
        load_start = perf_counter()
        selected = identity["model"]
        kwargs = {"revision": selected["revision"], "local_files_only": not allow_download}
        tokenizer = AutoTokenizer.from_pretrained(selected["checkpoint"], use_fast=True, **kwargs)
        model = AutoModel.from_pretrained(selected["checkpoint"], use_safetensors=True, **kwargs)
        manifest.update(model_class=type(model).__name__, tokenizer_class=type(tokenizer).__name__,
                        loading_seconds=perf_counter() - load_start)
        extract_start = perf_counter()
        rep = identity["representation"]
        vectors, accepted, excluded = extract_vectors(records, tokenizer, model,
            pooling=rep["pooling"], batch_size=rep["batch_size"], max_length=rep["max_length"], device=device)
        if device == "mps":
            torch.mps.synchronize()
        elif device == "cuda":
            torch.cuda.synchronize()
        manifest["extraction_seconds"] = perf_counter() - extract_start
        np.save(output / "vectors.npy", vectors, allow_pickle=False)
        _json_write(output / "examples.json", {"accepted": accepted, "excluded": excluded})
        manifest.update(status="completed", research_ready=not staging,
                        input_ids=[r["id"] for r in records], ids=[r["id"] for r in accepted],
                        excluded_ids=[r["id"] for r in excluded],
                        shape=list(vectors.shape), dtype=str(vectors.dtype),
                        layers=list(range(vectors.shape[1])),
                        memory_after_forward=memory(torch, device),
                        files={name: sha256(output / name) for name in (
                            "vectors.npy", "examples.json", "config.toml", "dataset.jsonl", "sources.json")})
    except Exception as exc:
        if isinstance(exc, NoUsableExamples):
            _json_write(output / "examples.json", {"accepted": [], "excluded": exc.exclusions})
        manifest["error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        manifest["total_seconds"] = perf_counter() - started
        _json_write(output / "manifest.json", manifest)
    return output


def read_cache(directory, *, expected_identity, expected_ids):
    """Verify input identity, file bytes and exact example order before reuse."""
    import numpy as np

    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["status"] != "completed" or manifest["identity"] != expected_identity:
        raise ValueError("Cache is incomplete or identity differs.")
    if manifest["input_ids"] != list(expected_ids):
        raise ValueError("Cache input ID order differs.")
    required = {"vectors.npy", "examples.json", "config.toml", "dataset.jsonl", "sources.json"}
    if set(manifest["files"]) != required:
        raise ValueError("Unexpected cache files.")
    for name, digest in manifest["files"].items():
        if sha256(directory / name) != digest:
            raise ValueError(f"Cache integrity failure: {name}")
    for key, name in (("config", "config.toml"), ("dataset", "dataset.jsonl"), ("sources", "sources.json")):
        if manifest["files"][name] != expected_identity["inputs"][key]:
            raise ValueError("Snapshot differs from expected identity.")
    examples = json.loads((directory / "examples.json").read_text(encoding="utf-8"))
    accepted, excluded = examples["accepted"], examples["excluded"]
    ordered = sorted(accepted + excluded, key=lambda item: item["input_index"])
    if ([r["id"] for r in ordered] != list(expected_ids)
            or [r["input_index"] for r in ordered] != list(range(len(expected_ids)))
            or [r["id"] for r in accepted] != manifest["ids"]
            or [r["id"] for r in excluded] != manifest["excluded_ids"]):
        raise ValueError("Cache metadata ID/order mismatch.")
    vectors = np.load(directory / "vectors.npy", allow_pickle=False)
    if (list(vectors.shape) != manifest["shape"] or vectors.ndim != 3
            or len(vectors) != len(accepted) or str(vectors.dtype) != "float32"
            or manifest["dtype"] != "float32" or not np.isfinite(vectors).all()
            or manifest["layers"] != list(range(vectors.shape[1]))):
        raise ValueError("Invalid vector shape, dtype, layer order or values.")
    return vectors, examples, manifest


def export_pilot_cache(directory, prepared_run):
    """Export the existing probing consumer's per-layer index and paired mask."""
    import numpy as np
    from ..data.handoff import apply_exclusions, check_layer
    from ..probing.inputs import load_run

    run_manifest, config, records, original = load_run(prepared_run)
    enabled = [model for model in config["models"] if model["enabled"]]
    if (len(enabled) != 1 or enabled[0]["name"] != "berturk"
            or enabled[0]["checkpoint"] != "dbmdz/bert-base-turkish-cased"):
        raise ValueError("Prepared pilot export requires BERTurk alone.")
    identity = cache_identity(prepared_run / "config.toml", prepared_run / "dataset.jsonl",
                              prepared_run / "sources.json", model_name="berturk",
                              device=json.loads((directory / "manifest.json").read_text())["identity"]["device"],
                              staging=False)
    vectors, examples, manifest = read_cache(directory, expected_identity=identity,
                                              expected_ids=[r["id"] for r in records])
    if vectors.shape[1:] != (13, 768):
        raise ValueError("BERTurk pilot requires 13 layers of width 768.")
    eligible = set(original["cache_ids"])
    failures = {r["id"]: r["reason"] for r in examples["excluded"] if r["id"] in eligible}
    retained = apply_exclusions(original, records, failures)
    positions = {example_id: i for i, example_id in enumerate(manifest["ids"])}
    rows = [positions[example_id] for example_id in retained["cache_ids"]]
    index = {
        "checkpoint": enabled[0]["checkpoint"], "revision": enabled[0]["revision"],
        "tokenizer_revision": enabled[0]["revision"], "pooling": config["representation"]["pooling"],
        "inputs": {k: v["sha256"] for k, v in run_manifest["inputs"].items()},
        "failures": failures, "paired_exclusions": retained["exclusions"], "layers": [],
        "extraction_manifest_sha256": sha256(directory / "manifest.json"),
        "note": "Full alignment, fragmentation and compute metadata are in examples.json and manifest.json.",
    }
    # Write the index last; partial exports never look like a consumable cache.
    if (directory / "index.json").exists() or any(directory.glob("layer-*.npy")):
        raise FileExistsError("Pilot export already exists or was partially written.")
    for layer in range(13):
        matrix = np.ascontiguousarray(vectors[rows, layer, :])
        check_layer(retained, retained["cache_ids"], matrix, hidden_size=768)
        filename = f"layer-{layer:02d}.npy"
        with (directory / filename).open("xb") as stream:
            np.save(stream, matrix, allow_pickle=False)
        index["layers"].append({"layer": layer, "file": filename,
                                "sha256": sha256(directory / filename), "ids": retained["cache_ids"]})
    _json_write(directory / "index.json", index)
    return directory / "index.json"


def extract_prepared_cache(prepared_run, output, *, device="cpu", allow_download=False):
    from ..probing.inputs import load_run

    # Authenticate the prepared inputs and handoff before loading any model.
    load_run(prepared_run)
    extract_cache(prepared_run / "config.toml", prepared_run / "dataset.jsonl",
                  prepared_run / "sources.json", output, model_name="berturk",
                  device=device, staging=False, allow_download=allow_download)
    return export_pilot_cache(output, prepared_run)
