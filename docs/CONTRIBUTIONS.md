# Contribution record

Planned ownership is in [TEAM_PLAN.md](TEAM_PLAN.md). Record completed work here with evidence. The record distinguishes team reviews from technical work assisted by Codex.

| Date | Contributor(s) | Work completed | Evidence (file, run, commit, or review) | Checked by |
| --- | --- | --- | --- | --- |
| 2026-12-17 | Halil's candidate generator from #29 and Codex assisting Samet | Integrated pilot generation and added independent local forms, comparison and split tooling | [Workflow](PILOT_REVIEW.md), [tests](../tests/test_pilot_release.py) | Human data review pending |
| 2026-12-17 | Codex assisting Samet's work package | Pilot validation fixes, scoring, baselines, frozen-vector probes, regression tests and draft literature notes | [Tests](../tests/test_probing.py), [protocol](PILOT_PROBING.md), [literature](PROBING_REVIEW.md) | Human review pending |
| 2026-12-17 | Codex assisting Fatmanur's work package | Frozen all-layer extraction, alignment, pooling, checked caches and pilot export; real BERTurk fixture audit; encoder/tokenization literature and methods draft | [Handoff and validation](FATMANUR_HANDOFF.md), [extractor](../src/turkish_morphology/representations/README.md), [source notes](LITERATURE_REVIEW.md#encoder-and-tokenization-review-15) | Samet's review pending; no data approval or research experiment claimed |
| 2026-12-20 | Codex assisting Samet | Three-reviewer forms, evidence and keyboard controls, pending expansion and exploratory consensus subset | [Review workflow](PILOT_REVIEW.md), [extension](PILOT_EXTENSION.md), D012 | Team cross-review pending |
| 2026-12-21 | Codex assisting Samet | Verified inventory replay and implemented the exploratory three-encoder runner with a common evaluation set | [Run instructions](MATRIX.md), D013 | Team review pending |
| 2026-12-21 | Team review reported by Samet | Joint decision on all 50 reference resolutions, both disputed stems and the expanded inventory | Private joint record, [D014](D014.md) | Individual exports cover the first 328 |
| 2026-12-21 | Codex assisting Samet | Expanded run, uncertainty, controls, independent candidate packet, paper and Turkish presentation | [D014](D014.md), manuscript and slide sources | Independent rerun and scientific cross-review pending |
| 2026-12-22 (recorded) | Samet, Fatmanur and Halil | Completed the short screening of 93 review cards with two decisions per card | [Aggregate](../reports/D015/exploratory.json), private exports | 21 disputed families excluded from this exploratory evaluation |
| 2026-12-22 | Codex assisting Samet | Verified earlier outputs, prepared the D016 plan, paired inference, held-out comparison, error analysis, IEEE updates and Turkish slides | [Reproduction](../reports/D016/README.md), [article](../paper/verified/main.pdf) | Independent reproduction, authorship confirmation and human cross-review pending |
| 2026-12-24 | Codex assisting Halil | Checked regular inflection and bundle support, recounted the public prefilter and BOUN case distributions, revised the IEEE data sections for #17 and #20 | [Data checks](../paper/verified/README.md#public-data-checks-for-sections-iii-vi-and-vii), [tests](../tests/test_case_design.py) | Private split, review evidence and cross-review pending |
| 2026-12-25 | Codex assisting Halil | Audited the private D014 and D015 handoff, reconstructed review coverage and reran character and majority controls | [Aggregate evidence](../reports/D015/data-audit.md) | Individual votes and encoder predictions unavailable in this handoff. Exploratory only. Peer review pending. |

Useful categories include conceptualization, methodology, data curation, software, validation, formal analysis, visualization, writing, and review. Record joint work explicitly. Use actual work rather than assigned tasks when discussing manuscript authorship and order.

The initial repository scaffold and planning drafts were prepared with AI assistance at the team's request; they require team scientific review. Do not treat generated plans as completed experiments or independent human validation.
