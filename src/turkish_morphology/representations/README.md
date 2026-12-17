# Representation extraction handoff

Lead: Fatmanur; reviewer: Samet. Implement token alignment, frozen encoder evaluation, all-layer extraction, and target-word pooling here.

The isolated-word extractor is implemented in `extraction.py`; character
alignment lives in `alignment.py` and imports no ML stack. Models stay frozen,
in eval/inference mode. Layer 0 is the embedding module output; every block
output follows. Mean, first and last pooling exclude special tokens and padding.
Only fast tokenizers with right padding are supported. Context templates and
composition-holdout manifest auditing are not implemented.

## Run explicitly

From the repository root with the ML extra installed:

```sh
PYTHONPATH=src .venv-ml/bin/python -m turkish_morphology.representations \
  --config configs/pilot.toml --dataset data/examples/nominal.jsonl \
  --model berturk --device cpu --staging \
  --output results/runs/issue-8-fixture
```

`--output` must be new. Loading is local-only unless `--allow-download` is
specified. The illustrative data require `--staging`; their cache records
`research_ready=false` even though extraction can complete. Without that flag,
release validation is mandatory. An explicit dataset path is authoritative;
the original config is preserved even when its proposed dataset path differs.
Enable an additional pinned model in a separate config to extract it. Change
`representation.pooling` in a separate config for first/last comparisons.
There is no silent device fallback. Release validation alone does not certify
class support, frozen external split manifests, or human-review quality.

The untruncated tokenization must cover every character. Unknown tokens,
invalid/missing target offsets and inputs longer than `max_length` (including
special tokens) are rejected. No partly truncated target is passed to the
encoder. Accepted and excluded IDs retain original input indices; downstream
cross-model evaluations must explicitly intersect eligible IDs and report
the exclusions, rather than assume identical support.

## Handoff format and reuse

Each cache contains:

- `vectors.npy`: float32, axes `[accepted example, layer, hidden dimension]`.
- `examples.json`: accepted/excluded examples with original index, ID, surface,
  root type, split, offsets, tokens, input IDs, special/attention masks;
  accepted items add target positions and fragmentation count, exclusions add
  a reason.
- `config.toml`, `dataset.jsonl`, `sources.json`: exact input snapshots.
- `manifest.json`: completed/failed status; all input IDs; accepted/excluded ID
  order; model/tokenizer revision; input/code/package hashes and identities;
  vector shape/dtype; hardware, timings and memory; SHA-256 for output files.

Never load a cache solely because its directory exists. Consumers must retain
the expected identity and full original ID order:

```python
from pathlib import Path
from turkish_morphology.representations.extraction import cache_identity, read_cache

identity = cache_identity(
    Path("configs/pilot.toml"), Path("data/examples/nominal.jsonl"),
    Path("data/source_registry.json"), model_name="berturk", device="cpu", staging=True,
)
vectors, examples, manifest = read_cache(
    Path("results/runs/issue-8-fixture"), expected_identity=identity,
    expected_ids=["example-real-001", "example-nonce-001"],
)
assert manifest["ids"] == [item["id"] for item in examples["accepted"]]
layer_12 = vectors[:, 12, :]
```

`read_cache` checks identity, bytes, shape, finite values and ID/index order.
Dataset/config/source changes, software/implementation changes and pooling
changes invalidate reuse. These hashes detect accidental changes; they are
not signatures against deliberate rewriting of manifests. Existing caches are
never overwritten. Failed caches cannot be consumed. Large vectors and run
directories remain ignored by Git; publish permitted artifacts separately at
the data handoff stage.

Process peak RSS is a lifetime high-water mark, not isolated inference memory.
MPS counters use unified memory and must not be added to RSS. Timings include
tokenization, transfers and validation in extraction; they are single runs,
not hardware benchmarks. Fresh mBERT/XLM-R execution and full pilot cache
delivery remain separate work.

## Prepared pilot → Samet's probe interface

Once an approved pilot is available, prepare it with the existing foundation
command, then use its printed run directory:

```sh
PYTHONPATH=src .venv-ml/bin/python -m turkish_morphology prepare-run \
  --config configs/pilot.toml --dataset data/processed/approved-pilot.jsonl
PYTHONPATH=src .venv-ml/bin/python -m turkish_morphology.representations \
  --prepared-run results/runs/RUN_ID --device cpu --output cache/berturk-PILOT_VERSION
PYTHONPATH=src .venv-ml/bin/python -m turkish_morphology probe results/runs/RUN_ID \
  --cache cache/berturk-PILOT_VERSION/index.json --output results/runs/RUN_ID/paired
```

`--prepared-run` authenticates the prepared config, dataset, sources and
`pilot_handoff.json` and forbids staging overrides. It produces the full audit
cache plus `index.json` and `layer-00.npy` through `layer-12.npy`, exactly as
specified in [PILOT_PROBING.md](../../../docs/PILOT_PROBING.md).
The exported matrices exclude training nonce audit rows and apply the existing
paired exclusion rule: failure on either eligible member removes both members
of that pair/feature bundle. The index retains original failure reasons;
`paired_exclusions` also lists partners removed by that rule. The consumer
reconstructs and validates the same mask. Partial exports have no index, and
existing layer files cannot be overwritten. The explicit dataset mode is a
general extraction cache and does not independently create a probing index.

## Verification

```sh
PYTHONPATH=src .venv-ml/bin/python -m unittest discover -s tests -v
PYTHONPATH=src .venv-ml/bin/python -m unittest discover -s tests_ml -v
```

The first suite requires only foundation dependencies. The second explicitly
requires torch/numpy/transformers and uses hand-computable model outputs; it
downloads no models. It checks pooling against gold values, batching and ID
order, frozen weights, exclusions, nonfinite states, cache tampering and the
staging/release boundary, plus the real probing consumer's per-layer join and
paired exclusion behavior. Real pretrained inference must be run separately:

```sh
PYTHONPATH=src HF_HUB_OFFLINE=1 .venv-ml/bin/python tests_ml/smoke_pretrained.py \
  results/runs/issue-8-fixture --report results/runs/issue-8-fixture/pretrained-audit.json
```

That audit reloads cached BERTurk, checks all three pooling modes against
independent per-word forwards, compares the saved mean vectors and hashes all
model state tensors before/after. Its report must be new. Actual December
validation and the temporary environment workaround are in
[FATMANUR_HANDOFF.md](../../../docs/FATMANUR_HANDOFF.md).
