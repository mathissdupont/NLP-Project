# D015 data audit · 25 December 2026

This retrospective check covers the exploratory analysis in sections III and VI of the [verified article](../../paper/verified/main.pdf). It leaves the frozen inputs, predictions and votes untouched. The [original protocol](../../docs/RESEARCH_PROTOCOL.md) predates the short review. No prospective release approval follows from this audit.

## Evidence

- All 21 files listed in the handoff checksum manifest matched. The two convenience tables agreed with the JSON records for 340 pairs and 19,098 forms across three inventories. The checksums establish consistency with the supplied manifest. The [tracked inventory summary](inventory-summary.json) provides a separate reference for the D015 candidates.
- The generator reproduced the candidate manifest and all five recorded file digests, including screening, rejected lemmas and nonce attempts. Of 953 noun lemmas, 436 passed the prefilter. Before reaching 280 pairs, 11 lemmas failed the collision check and ten lacked a suitable partner. The remaining 135 were never reached. These 21 early failures are separate from the 21 later disputes.
- Recomputing number, possession and case yielded the recorded surfaces, segments and tags. Matched sides shared suffixes. No normalized root or surface overlapped between D014 (1,632 forms), the unassigned earlier packet (666) and D015 (16,800), or across the three selected D015 partitions. This checks exact matches after NFC and Turkish lowercasing. It cannot rule out derivational links, proper names or pretraining exposure.
- Seed 4821 reproduced the 96/24/120 allocation from the 259 eligible pairs. The ordered 14,400 selected IDs matched the supplied split. The 19 reserve pairs were eligible but unused. The [case design tests](../../tests/test_case_design.py) also check the archived class counts.

| Partition | Pairs | Forms per side | Per case per side | Human audit, both sides | Real forms flagged for another case |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training | 96 | 2,880 | 480 | 68 | 18 |
| Development | 24 | 720 | 120 | 12 | 3 |
| Test | 120 | 3,600 | 600 | 104 | 26 |
| Total | 240 | 7,200 | 1,200 | 184 | 47 |

Only real forms entered fitting and tuning. Each side of each family has 30 forms, with 1, 5, 14 and 10 forms carrying zero, one, two and three suffixes respectively. The six cases are balanced. Possessors and stem sound classes are not. The [planning analysis](sensitivity.json) used a hypothetical 0.08 effect and 0.30 standard deviation for the 120 test pairs. Its assumptions do not confer confirmatory status.

## What the review establishes

Regenerating the [short review](short-audit.json) reproduced its digest, 93 cards and 264 displayed forms. The 21 disputed families account for 64 displayed forms and the seven reviewed reserve families for 16. That leaves 184 displayed forms from 65 selected families. Of the 14,400 selected forms, 14,216 had automatic checks only.

Zeyrek returned multiple readings for 2,544 of the 8,400 real candidates. The [case filter](../../src/turkish_morphology/publication/quick.py) specifically flagged an alternative nominal case on 76 real forms. Of these, 24 were excluded, five were in reserve and 47 remained across 34 selected families. These are possible competing readings, not confirmed labeling errors. The evaluation uses the generated reading. Reviewers saw the labels and made one decision per card.

The [aggregate decisions](exploratory.json) match the split summary. The handoff omitted individual exports. Agreement, pairwise kappa and reasons for individual exclusions could not be independently recomputed. No votes were inferred.

## Bundle checks and replay

The D014 diagnostic withheld six development and seven test combinations, leaving 362 real fitting forms and 24 development and 20 test forms per side. D015 instead crosses two 12-bundle panels with six shared bundles. Each arm fits 1,728 real forms on the same 96 roots. Held bundles were absent from the corresponding fit, with every component morpheme and feature value supported. The 24 test items per stem give 2,880 per side. D015 has no separate prospective development and test composition holdouts.

Local re-fits reproduced the archived metrics for majority, all-position character, its crossed C=10 control, and both ending widths. The two-character model made 50 nonce errors, 46 on bare stems. The handoff did not include encoder vectors or predictions. No encoder re-fit or new evaluation split is claimed.

## Reproduce with authorized inputs

Use a private staging directory outside Git. Supply the original D014 split and dataset, the independent packet, the matched-case-02 candidate files and the D015 short-run split at their project-relative paths. Include the three pinned sources under `data/raw/` as in the [candidate instructions](README.md#candidate-workflow), plus copies of `data/source_registry.json` and `configs/`. Keep all private rows and logs local.

Use the foundation dependencies, NumPy, SciPy, scikit-learn and [publication dependencies](../../requirements/publication.txt). The audit ran with Python 3.14, Zeyrek 0.1.3, NumPy 2.5.5, SciPy 1.18.1 and scikit-learn 1.10.0. Run from the staging directory with the project location set in `$repo`.

~~~powershell
$env:PYTHONPATH = Join-Path $repo "src"
$env:PYTHONUTF8 = "1"
python -B -P (Join-Path $repo "paper/verified/check_private.py") --replay
~~~

The [checker](../../paper/verified/check_private.py) prints aggregate counts. Omit `--replay` to skip candidate regeneration and baseline fitting. To reproduce individual review statistics or encoder results, follow the [full private replay](../../paper/expanded/README.md#private-replay) with the additional original inputs.
