# Pilot evaluation for issues 10–12

The pilot evaluates five nominal targets on matched real and nonce roots. Only reviewed, released data can enter the CLI. For an offline check without real data, use the synthetic integration tests.

```sh
python -m pip install -e '.[probe]'
python -m unittest discover -s tests -p test_probing.py -v
```

## Run and reproduce

From the repository root, substitute the approved pilot file and the run ID printed by the first command. Each output must be a fresh directory. Keep raw data, identities, generated caches and results outside Git.

```sh
python -m turkish_morphology prepare-run --config configs/pilot.toml --dataset data/processed/approved-pilot.jsonl
python -m turkish_morphology probe results/runs/RUN_ID --output results/runs/RUN_ID/baselines
python -m turkish_morphology probe results/runs/RUN_ID --cache cache/berturk/index.json --output results/runs/RUN_ID/paired
```

The last command recomputes both baselines on the same retained population as the encoder. Use these for comparisons when alignment exclusions change coverage. Preserve the prepared directory, cache, evaluation artifacts and environment. To reproduce, rerun the same command with a fresh output path. A missing `evaluation.json` means the evaluation did not finish.

## Cache interface proposed for issues 8–9

The consumer reads one BERTurk base checkpoint, embedding layer 0 and blocks 1–12. Store the following fields in the JSON index.

| Field | Content |
| --- | --- |
| `checkpoint`, `revision`, `tokenizer_revision`, `pooling` | Same checkpoint, exact model and tokenizer commit, and pooling as the prepared pilot |
| `inputs` | Map each of `dataset`, `config`, `sources`, `pilot_handoff` to its SHA-256 string from the prepared manifest |
| `failures` | Map original failed cache IDs to nonempty reasons. Use `{}` for none. The consumer reapplies paired exclusions. |
| `layers` | Array of 13 objects. Each contains integer `layer`, relative `file`, file `sha256` and the full ordered `ids` array after exclusions. |

Each layer is a finite native float32 NumPy .npy array of shape [N, 768] in retained handoff order. Export offsets, token counts, truncations, fragmentation, hardware and timing alongside this index for the extraction audit. The consumer validates the matrix and join. The extraction team must still verify pooling and token alignment. See [the fixture builder](../tests/test_probing.py) for an executable example with random arrays.

## Decisions and outputs

- Read `retained.json` for task membership, schema order and exclusions. Fit only on accepted real training forms. Filter both possessor tasks to applicable words.
- Majority ties follow schema order. Character TF-IDF uses the configured inclusive range (1–4 by default) without lowercasing. Learn vocabulary, IDF and per-layer standardization on training rows only.
- Fit L2 logistic regression with LBFGS for each feature, seed and representation. Search the same C grid on real development macro-F1. Choose the smallest C on ties. Store all trials in `selection.json` before predicting on nonce or test groups. Report every layer. A deterministic solver on a fixed split can give identical scores across seeds. Those repeats provide no evidence about split uncertainty.
- Missing training or real-development classes skip that learned model with a recorded reason. Empty training also skips majority. Review every skip before interpreting scores. Predictions are stored as one JSONL row per applicable evaluation ID and model plan. No fit rows appear there.
- In `metrics.json`, matrix rows are gold and columns are predictions in fixed order. F1 equals 2TP divided by gold support plus predicted count. A supported class with no predictions scores zero. For zero gold support, class F1 and fixed-inventory macro-F1 are null. Empty groups also have null accuracy. The paired gap is real minus nonce test macro-F1, null when either score is undefined. Always inspect absolute scores and counts.
- `evaluation.json` records checksums, scope, skipped-plan status, runtime, code state and package versions. Model outputs from synthetic fixtures are exclusively software checks. The three-model study and paired bootstrap belong to later issues.
