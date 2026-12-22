# Research decision log

Dates use the team's Europe/Istanbul calendar. This log records local planning, not external preregistration.

| ID | Date | Decision | Rationale | State / evidence |
| --- | --- | --- | --- | --- |
| D001 | 2026-10-24 | English README and planned manuscript; Turkish internal team plan | Keep the research accessible and the team workflow practical | Initial direction; README and TEAM_PLAN.md |
| D002 | 2026-10-24 | Core nominal study first, verbal morphology later | Separate noun possession from verbal person/tense; keep the first study manageable | Draft protocol |
| D003 | 2026-10-24 | Start the pilot with BERTurk, frozen weights, isolated words, mean pooling | Establish correctness and cost before expanding the model matrix | Proposed settings in configs/pilot.toml |
| D004 | 2026-10-24 | Pair/root-disjoint partitions and documented nonce screening | Reduce leakage and avoid claiming verified pretraining novelty | Data contract and integrity checks |
| D005 | 2026-10-24 | First schema supports regular, non-alternating stems | Make root/segment identity explicit before adding morphophonological alternation | Schema v0.1.0 |
| D006 | 2026-10-24 | Initial work-package allocation | Give every member implementation, review, reading, and writing responsibilities | Proposal in TEAM_PLAN.md; team review pending |
| D007 | 2026-12-14 | #4 pilot source and screening proposal by Codex for Halil | Use pinned UD Turkish GB plus Zemberek headwords over dictionary-only lookup to catch attested inflections. Pair on phonological class and exclude unresolved isolated-form collisions. | Pending team review. See DATA_SPEC.md, data/source_registry.json and data/screening.py in the package. No main-test outputs inspected for this change. No prior results affected. |

For a new entry include: question; considered options; decision; contributors; date; affected files; whether main-test results had already been inspected; and impact on earlier results. Mark superseded decisions rather than silently rewriting history.

## D008 · 2026-12-14 · Pilot data handoff proposal (#3)

Codex prepared this proposal for Halil's data review. The current release
check can admit a pair with different feature bundles. Require matching
bundles and derive ordered cache and per-target ID lists from the validated
snapshot. A separate list per consumer could silently change populations.
The suggested development policy selects on real examples only to preserve
a transfer diagnostic on nonce examples. The alternative of tuning on both
populations would change that interpretation.

For paired comparisons, apply the union of alignment exclusions to the
same feature bundles on both sides. Keeping unequal subsets could change
the measured gap. This may reduce already sparse class support. Preserve
the original handoff and recount support after filtering.

| Review area | Proposed check before closing #3 | State |
| --- | --- | --- |
| Halil · data | Inspect ambiguous forms and paired exclusions. Confirm the noun/possessor distinction and training mask. | Pending |
| Fatmanur · representations | Confirm the pooled float32 layer layout, offsets, ordering and exclusion log. | Pending |
| Samet · evaluation | Confirm fixed labels, real-dev selection, baseline layer convention and unsupported classes. | Pending |
| Team · isolation | Confirm the versioned family overlap audit and change log before main evaluation. | Pending |

Record actual review links, dates and agreed revisions here when available.
The offline checks run with `python -m unittest discover -s tests -p test_research_integrity.py -v`.

Affected files include DATA_SPEC.md, RESEARCH_PROTOCOL.md, data/handoff.py
and experiments.py. No main-test results inspected and no existing results
changed. Pending team review of data, cache layout, development policy and
prediction fields. No human sign-off is recorded here.

## D009 · 2026-12-17 · Pilot scoring and regularization (#10–12, #16)

Codex prepared this implementation for Samet's work package. Team review is pending.
Using only observed classes would change the macro-F1 denominator across
populations. Keep the inventory fixed, flag missing gold support and return
null for the aggregate. Require complete training and real-development
coverage for model search. Use the smallest C on ties to prefer stronger
regularization. Apply alignment losses to both baselines and probes.
See [pilot commands](PILOT_PROBING.md) and [evidence](PROBING_REVIEW.md).
Affected files include configs/pilot.toml, the evaluation and probing
packages and RESEARCH_PROTOCOL.md. No main-test outputs were opened.
Only synthetic classifier tests were performed. No prior results changed.

## D010 · 2026-12-17 · Candidate review and allocation tools (#32)

Codex prepared these tools for Samet, building on Halil's candidate generator.
The marginal support count in #30 can admit an unseen combination after
human exclusions. For the proposed root-generalization pilot, require
all evaluated bundles in real training as well. Rank eligible allocations
by a seeded SHA-256 digest before modeling. The team still needs to agree
the seed, sizes and protocol under #3. See [the review procedure](PILOT_REVIEW.md).
No observations approved, real splits frozen or main-test results inspected.
The implementation does not change earlier research results.

## D011 · 2026-12-17 · Full-word alignment and cache export (#8–9)

Codex prepared this implementation for Fatmanur; team review remains pending.
Question: retain partly tokenized words or fail closed? Tokenize without
truncation, require full original-character coverage with fast-tokenizer
offsets, and reject unknown or overlength targets. This avoids silently pooling
partial words. Keep special tokens/padding out of mean/first/last pooling and
retain embedding output as layer 0. Context alignment remains out of scope.
Store all accepted dataset rows in an auditable tensor; export only eligible
pilot rows through the already agreed handoff, including paired bundle
exclusions and removal of training nonce audit rows. The alternative of
inventing a second probe interface was rejected in favor of the existing
`probing.inputs.load_cache` contract. Files: representations package, optional
ML tests, literature/source records and paper methods. Only illustrative and
synthetic software fixtures were examined; no main-test results were inspected
and no earlier research results were changed. Real pilot delivery still
depends on #6. Evidence and limits: [FATMANUR_HANDOFF.md](FATMANUR_HANDOFF.md).

## D012 · 2026-12-20 · Exploratory consensus pilot

Samet requested an exploratory integration run. Before scoring, Codex chose
split seed 42 and 8/2/2 whole pairs for train/dev/test. Use all three complete
logs from the original inventory. Keep a matched feature bundle only when
all reviewers accept both sides with the same full analyses as the key.
Defer the other bundles symmetrically and keep all original disagreements.
No automatic expansion rows enter the run. The separate extension inventory
and its attempted families remain reserved for the main-test overlap audit.

Use the existing pilot configuration, real training rows and real development
macro-F1 for regularization. For each task report the layer with the highest
mean real development macro-F1 over the configured seeds, breaking ties by
lower layer number. Evaluate the two baselines on the same eligible IDs.
The gap is real minus nonce test macro-F1. Repeated deterministic seeds
provide no split uncertainty estimate. A consensus subset can favor easier
items. This integration run cannot settle the main research question.

The team protocol decision, disputed forms and extension release remain
open. The strict freeze command continues to require resolved reviews.

## D013 · 2026-12-21 · Pilot inventory and exploratory model comparison

Record the team's reported pool review separately from per-row evidence.
The [receipt](../data/pilot-extension-v1.receipt.json) identifies the replayed
1,632-row inventory. All rows remain unassigned. Preserve raw votes and hold
flags. Exclude attempted pilot families from later main-test selection.

Extend the D012 procedure to mBERT and XLM-R on the same existing split.
Intersect eligible paired IDs across the three tokenizers before any fitting.
Apply D012 selection per model and task, with both baselines on that same
intersection. Prior BERTurk test results are known. This is exploratory.
See the [run instructions](MATRIX.md). Formal protocol approval is outstanding.

## D014 · 2026-12-21 · Expanded pilot

Samet reported joint team acceptance of all 1,632 pilot forms, including
the 50 reference resolutions and the nonce stems sahem and ocotüs. The
private joint record identifies the original review team. No additional
individual votes are inferred. The raw 328-row logs and staging inventory
remain unchanged. Keep the original twelve D012 assignments. Sort the 24
new pair IDs by SHA-256 of "42:" followed by the ID. Use the first three
for development, the next three for test and the rest for training.
Check full class and training bundle coverage before scoring.

Reuse D013 selection with five seeds and all encoder layers. Use 2,000
paired family bootstrap draws (seed 42) on fixed selected predictions.
Average scores over seeds within each draw. Report invalid draws separately
and percentile limits conditional on full support. Summarize uncertainty
descriptively. The two earlier test pairs are already known.
Use seed 42 for secondary controls and keep their results separate.
The expanded run does not establish an independent main test.
