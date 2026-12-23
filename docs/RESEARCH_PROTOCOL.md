# Research protocol v0.1

**State** · Original draft for team review, created 2026-10-24. Pilot results have since been examined. See [D014](D014.md) for actual decisions and deviations. Independent evaluation still requires prospective approval and isolation checks.

## Scope and estimands

Use frozen encoders and supervised linear probes to study the accessibility of nominal `Number`, `Case`, `Possession`, `Person[psor]`, and `Number[psor]`. Possessor targets are evaluated only on possessed examples. Verbal morphology and sentence contexts are extensions after the core study.

The primary comparison is the difference in per-feature macro-F1 between held-out real roots and screened nonce roots, using the same probe and matched feature support. Report absolute scores, class counts, and baseline performance alongside each gap. The unit of lexical independence is the matched root pair.

## Pilot versus main study

The pilot is for debugging, annotator agreement, class coverage, and compute estimation. It begins with BERTurk, isolated words, mean pooling, and the proposed settings in `configs/pilot.toml`. The example records in `data/examples/` are schema demonstrations, not pilot observations.

Before the main study, record the final inventory size, source licenses, exclusion rules, validation procedure, split assignment seed(s), composition holdouts, hyperparameter search, and primary comparisons. Exclude pilot root families from the main test set. Record the frozen protocol/data/config hashes before opening main-test outputs.

## Dataset integrity

- All inflections of a root remain in one train/dev/test partition.
- Both members of a matched real/nonce pair remain in one partition; derivatives share the same pair ID.
- Root IDs and normalized root strings must agree on partition membership.
- Identical surface forms cannot cross partitions, even under different IDs.
- Retain Turkish characters; use Unicode NFC. Do not apply generic ASCII conversion or English-style case folding to Turkish roots.
- Only accepted forms enter a release; nonce acceptance also requires documented screening.
- Surface ambiguity must be identified by morphological review. The pilot will exclude unresolved ambiguous analyses from isolated-word classification. Exact duplicate forms are rejected within a release to prevent repeated weighting; an ambiguity-aware extension needs a versioned schema/protocol change.
- Pair counts, class distributions, feature-bundle support, suffix/allomorph coverage, and fragmentation are reported before modeling. A structural validator cannot establish linguistic correctness or adequate statistical support.

## Extraction and fitting

Pin each enabled checkpoint and tokenizer to the same verified commit revision for the initial study. Record any later divergence explicitly. Keep encoders frozen and in evaluation mode; disable gradient accumulation for feature extraction. Preserve example IDs and token offsets. Reject truncation or unknown-token cases that destroy target-word alignment, and report exclusions per model.

Use all non-special target-word subwords for mean pooling. Treat the embedding output as layer 0. Train a separate regularized linear classifier per feature/layer; fit transformations on the training set only. Select regularization and any headline layer on development data, with equal search budgets. Publish all layer profiles.

Train the root-generalization and real-to-nonce probes on real roots only. A record's split is its root-pair assignment: nonce members of training pairs can be retained in the dataset for audit, but must not enter probe fitting. The `probe_training_records` selector returns only accepted real-root training forms. The future fitting pipeline must use this selector after release validation.

## Pilot interfaces for team review (#3)

Use the [ordered ID lists](DATA_SPEC.md#pilot-data-handoff-for-3-proposal)
from the prepared run. The proposed selection rule fits only on real
training IDs, tunes on real development IDs and uses the same frozen
classifier on both evaluation sides. Record selection decisions before
looking at nonce diagnostics or test outcomes.

**Representation proposal for #8 and #9.** For each model, pooling mode and
layer, deliver a finite float32 matrix of shape `[N, H]` after pooling.
`N` equals the number of retained cache IDs. `H` comes from the pinned
encoder configuration. Include layer 0 and every encoder block output.
Store the ordered example IDs, layer index, checkpoint and tokenizer
revisions, dataset/config/handoff hashes, pooling, token offsets, subword
counts, shape, dtype and exclusion reasons alongside the matrix. Exclude
special tokens from pooling. Record alignment failures by ID. For shared
comparisons, remove both members of each affected evaluation bundle,
apply the same retained IDs to baselines, recount support and preserve
the original lists. Version the exclusion mask. A permutation, duplicate,
missing or extra ID after masking invalidates the join.

The [handoff checks](../src/turkish_morphology/data/handoff.py) run without
the ML stack. Pass the union of failed IDs and their reasons to
`apply_exclusions(original, records, reasons)` once. It returns a filtered
copy with the exclusions recorded. A missing training vector removes only
that real example from fitting. A missing evaluation vector also removes
the matching feature bundle on the other side. Save the filtered copy and
its SHA-256 alongside the cache. Use that copy for every compared model.
Call `check_layer(filtered, example_ids, matrix, hidden_size=H)` on each
pooled CPU buffer. The check reads the actual shape, type and values.

**Prediction proposal for #10–12.** Store one JSONL row per applicable ID
in the order of its retained group. Include `run_id`, `example_id`,
`pair_id`, `root_type`, `split`, `condition`, `model`, `layer`, `feature`,
`seed`, `gold` and `prediction`. Use the configured condition
`root_generalization` for both sides. Separate them by root type.
Give each baseline its own model name and a null layer. For a given
run/model/layer/feature/seed/condition, require one prediction per expected
ID, matching dataset metadata and gold label. Validate both labels against
the fixed inventory. Never substitute absent predictions with a class.
Call `check_prediction_group` on each dev/test group before scoring. Pass
expected run, model, layer, seed, group and feature from the evaluation
plan independently of the rows being checked. A valid but incorrect label
is a model error to score. A missing prediction invalidates the group.
An inapplicable group has no rows and no score. Extraction, fitting and
metric computation remain separate deliverables.

For example, the synthetic fixture in the tests has a real development
example with a nominative gold label. This row is valid input to scoring
even though the illustrative prediction is wrong.

```json
{"run_id":"synthetic","example_id":"dev-real","pair_id":"pair-dev","root_type":"real","split":"dev","condition":"root_generalization","model":"encoder","layer":0,"feature":"Case","seed":13,"gold":"Nom","prediction":"Acc"}
```

**Isolation.** Record every pilot version and its family inventory,
including rejected candidates. Before the main freeze, exclude pilot
families using normalized roots and derivation links even if IDs change.
For any revised screening, ambiguity policy, feature mask or split, log the
reason, inspected outputs and impact in DECISIONS.md. Version the affected
data and manifests, invalidate stale caches and repeat support checks.
Record hashes of the pilot inventories, the proposed main-test inventory
and the overlap report before opening main-test results. Resolve every
overlap or unknown family link first. A successful pilot handoff does
not establish main-test isolation.

## Conditions and controls

1. **Root generalization:** Held-out real roots with familiar bundles.
2. **Real-to-nonce:** Nonce roots paired with held-out real roots and matched on target support.
3. **Composition holdout:** New bundles whose constituent labels/morphemes are supported in training; use separate dev/test holdouts. Publish a bundle-coverage audit. The foundation validator does not yet implement this audit.
4. **Controls:** Majority, character n-gram, tokenization-only, layer 0, random encoder, and a separate word-type-overlap random-label diagnostic. Report protocol differences explicitly.

## Metrics and uncertainty

The [pilot implementation](PILOT_PROBING.md) locks hyperparameters on real development forms. The two baselines use model IDs `majority` and `char_ngram` with null layers. Keep macro-F1 undefined when any gold class is absent. Save absolute scores, counts and the signed difference between paired real and nonce scores for every seed and layer.

The [probe-control review](PROBING_REVIEW.md) motivates a separate repeated-type diagnostic. Its split, random-label mapping and output paths must remain separate from the unseen-family transfer experiment. For uncertainty, resample entire matched families together with all their forms. Recompute both macro-F1 scores and their difference on each draw. Report the number of draws missing a class and the handling rule before interpreting any interval.

Macro-F1 is primary; accuracy, per-class F1, confusion matrices, and support counts are secondary. Fix each task's label inventory before evaluation. Do not let absent predictions change which labels enter macro-F1. Flag unsupported labels rather than averaging them away.

The initial target is five seeded runs and 2,000 paired root-pair bootstrap replicates at 95% confidence. Treat seed variation and bootstrap uncertainty separately: report per-seed estimates and an explicitly defined aggregation. Resample the same paired root units for both sides of a transfer comparison. Do not pool inflected forms as independent observations or describe layer-wide exploratory patterns as a single confirmatory significance test.

## Research records and stopping

Stop the core study after the frozen matrix is complete or the documented compute budget is exhausted; do not stop based on a favorable result. Log missing/failed runs and rerun causes. Each prepared run gets a manifest; training code must separately mark completion only after outputs and checks exist.

`prepare-run` creates a **prepared** directory and snapshots inputs; it does not train an encoder/probe, test GPU determinism, or create results. The main-study pipeline, class-support audits, composition checks, inference, and statistics remain implementation work.

Interpret probing as decodability, not proof of causal use, human-like rule learning, or absence of memorization. Differences among checkpoints are observational comparisons with pretraining/tokenizer/size confounds.
