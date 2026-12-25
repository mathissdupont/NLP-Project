# Technical audit closure and reproducibility scope

Audit baseline: `3c4fc612990d1a4ae1f13b527cc2cd0c6a6e3c5e` (PR #41 included). This is a technical evidence summary, not completion of the independent main-study release.
No paper text or historical result was changed by this closure. No experiment or test suite was launched during closure.

## Evidence levels

Artifact integrity, reference-label rescoring, independent saved-vector classifier fitting, pretrained encoder extraction, and random encoder extraction are separate levels. The accompanying CSV keeps them separate.

| Table | Verified outcome | Important boundary |
| --- | --- | --- |
| I | Selected table rows reproduced across 1,025 evaluated conditions: 975 saved-vector encoder probes, 25 character n-gram and 25 majority conditions | Only the encoder conditions use saved vectors; majority does not fit a logistic classifier. 20 of 488,720 predictions differ at unselected layers; no fresh pretrained extraction |
| II | Six-fold, five-method saved-vector fitting and aggregate scores reproduced | Conditional on archived vectors; persistent standalone OOF prediction export is incomplete |
| III | 10,000 conditional paired-family resamples reproduced | Inherits Table II; not a new classifier or training-uncertainty estimate |
| IV | 8/9 displayed methods reproduced; complete pipeline 10/11 prediction files match | Trained XLM-R last selects C=1 rather than historical C=10; 37/7,200 predictions differ |
| V | New reproduction packet: all nine methods rescore to the historical aggregates; independent fitting matches five of six encoder methods | Original development predictions/vectors are unavailable; new supplied extraction is distinct from the first experiment |
| VI | Nine archived methods rescore exactly on four subsets; sentence resampling reproduced | Historical prediction replay, not a new encoder-to-test-prediction run |

## Random controls

All 15 fixed-seed random-encoder control cells were rerun sequentially using the original configurations, pinned tokenizer inputs, initialization seed 42, layer-12 target mean pooling, batch size 32, and frozen fitting/split protocol.
All 45 evaluation groups match in predictions, Macro-F1, accuracy, support and confusion matrices. All 75 C-grid development scores and selected C values match.
Historical random vectors are unavailable: embedding-level equality is not claimed.
The new runtime used PyTorch 2.14.1 on macOS/ARM; the historical manifest records 2.15.0 on Windows/AMD64. This difference was declared before the smoke run.

## Remaining limitations

- Trained XLM-R last numerical drift is unresolved. On BOUN development, the current C=1 replay differs from the supplied C=10 reproduction packet on 167/3,502 predictions; even a separately labelled C=10 diagnostic replay differs on five. The selection rule was not changed.
- First-experiment BOUN development predictions/embeddings and original optimizer/scaler/coefficient/intermediate-dtype records remain unavailable. New reproduction artifacts must not be labelled as recovered originals.
- Original annotation counts/agreement were checked. The targeted audit is not exhaustive independent gold-label creation, and the group extension decision is distinct from individual ballots.
- All 375 post-hoc descriptive slices were retained, including opposing directions and 100 slices with undefined Macro-F1 due to absent classes. The [count provenance and local verification receipt](AUDIT_COUNT_PROVENANCE.md) identifies the restricted aggregate inputs by SHA-256, gives the dataset/scenario breakdown and checks missing-class support against 2,250 class rows. Small subsets, repeated families/types and overlapping slices prevent treating rows as independent confirmatory tests. No adjusted-significance claim is made.
- The existing repeated-type label control is a fit-and-predict-on-the-same-types diagnostic; it is not a held-out repeated-observation evaluation.
- Conditional bootstrap intervals do not capture all training, selection, annotation or data uncertainty. Point rankings preserved under the assessed C scenarios do not establish unchanged statistical significance.

## Issue status and publication boundary

Issue #18 remains open and natively blocked by #17. Issue #17 remains open; among its recorded prerequisites, #13 is open and #14, #15 and #16 are closed.
Completed historical/pilot technical subtasks do not establish a frozen independent main-study matrix or replace data/protocol approval.
The manuscript remains author-owned; proposed wording changes and a detailed source-line evidence ledger are maintained separately for author review.

Only aggregate audit status is included here. Archives, raw sources, vectors, individual ballots, per-observation predictions, local reports, caches, machine paths and private evidence manifests are excluded.

## Public source anchors

- [Audit condition and exploratory-slice count provenance](AUDIT_COUNT_PROVENANCE.md)
- [Features and learning](https://github.com/mathissdupont/NLP-Project/blob/3c4fc612990d1a4ae1f13b527cc2cd0c6a6e3c5e/paper/verified/main.tex#L132)
- [BOUN development table](https://github.com/mathissdupont/NLP-Project/blob/3c4fc612990d1a4ae1f13b527cc2cd0c6a6e3c5e/paper/verified/natural.tex#L15)
- [Random-control implementation](https://github.com/mathissdupont/NLP-Project/blob/3c4fc612990d1a4ae1f13b527cc2cd0c6a6e3c5e/src/turkish_morphology/diagnostics.py#L155)
- [Issue #18](https://github.com/mathissdupont/NLP-Project/issues/18), [dependency #17](https://github.com/mathissdupont/NLP-Project/issues/17)
