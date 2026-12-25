# Turkish case transfer · verification edition

The [eight-page manuscript](main.pdf) updates the [earlier six-page study](../expanded/README.md). The [Turkish briefing](Turkce-Denetim.pdf) maps each original reference to its current number. New references 6–8 cover closely related studies. All three sources were located through a targeted literature search. This search cannot establish priority.

## Evidence and limits

- Table I uses the archived D014 scores in reports/D014/paired.csv. The pooling and segmentation controls use controls.csv and fragmentation.csv. These historical results were checked against the archived summaries.
- The D014 six-fold analysis, ending-width ablations, matched-budget comparison and 10,000 family resamples reproduced the stored results in reports/D015/{crossfit,endings,budget,conditional}.json. Training used stored representations.
- **Historical D015 verification.** The original re-fits used the private fixed split, reviewed inputs and original vector caches. All 11 prediction files and all 11 metric files matched the originals in that check. The report matched the [archived results](../../reports/D015/exploratory.json) used in Table IV and the last two figures. See the [private review and pilot history](../expanded/README.md).
- **Independent D015 reproduction.** Predictions matched exactly in 10 of 11 settings. For XLM-R with last-subword pooling (`xlmr_last`), 37 of 7,200 test predictions differed (0.51%). The development set selected `C=1` in the independent run and `C=10` in the archived run. The [reproduction notes in PR #41](https://github.com/mathissdupont/NLP-Project/pull/41) document the discrepancy. Its cause remains unresolved.
- diagnostic.json adds error counts by suffix status, ending collisions, and an exploratory paired t interval for the difference between the two-character model and the selected mBERT last-subword probe. The interval conditions on fitted models and has no multiplicity correction. The panel subset in this file uses the main fit. For both crossed fits use exploratory.json.
- Table V uses transfer.json. We extracted new representations for isolated noun tokens from [UD Turkish BOUN development data](https://github.com/UniversalDependencies/UD_Turkish-BOUN/blob/09521f40c90904df85524b8e0b43afba6e4c7823/tr_boun-ud-dev.conllu), version 09521f40, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The BOUN training file was previously used in screening and counting. We first inspected the ending baseline on the development data, then evaluated all nine methods on the same alphabetic subset. No BOUN labels were used for fitting or tuning. All checkpoint identifiers appear in configs/expanded.toml. The [D016 follow-up](../../reports/D016/README.md) then evaluated the test split separately. Table VI and the paired family plot come from that analysis.
- The new check is exploratory. Exact lemma exclusion does not eliminate pretraining overlap. Coverage is limited to alphabetic UD syntactic words in six cases. Repeated forms count as separate observations. We do not infer independent token-level replication. No individual vote was synthesized or changed.

## Public data checks for sections III, VI and VII

Run these from the repository root. The [design tests](../../tests/test_case_design.py) use the base project dependencies and archived reports. The two scripts below take local copies of public sources and emit counts only. Neither requires model weights or private votes.

1. For [check_pool.py](check_pool.py), place the pinned GB treebank and Zemberek dictionary from the [source registry](../../data/source_registry.json) and the BOUN training file from [publication.json](../../configs/publication.json) under `data/raw/` with their original filenames.
2. For [check_corpus.py](check_corpus.py), use the [BOUN development](https://github.com/UniversalDependencies/UD_Turkish-BOUN/blob/09521f40c90904df85524b8e0b43afba6e4c7823/tr_boun-ud-dev.conllu) and [test](https://github.com/UniversalDependencies/UD_Turkish-BOUN/blob/09521f40c90904df85524b8e0b43afba6e4c7823/tr_boun-ud-test.conllu) files at revision 09521f40. Pass their paths in that order. Both scripts check source hashes.

~~~powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -p test_case_design.py
python paper/verified/check_pool.py
python paper/verified/check_corpus.py .cache/tr_boun-ud-dev.conllu .cache/tr_boun-ud-test.conllu
~~~

| Claim | Evidence and scope |
| --- | --- |
| Candidate screening | The public configurations regenerate 121 reserved stems and proposals. Of 953 GB noun lemmas, 436 pass the initial filters. The check tests 30 forms per eligible stem for collisions within its generated paradigm. Later screening and pairing produced 280 pairs according to the [inventory summary](../../reports/D015/inventory-summary.json). |
| Human review | The [short audit](../../reports/D015/short-audit.json) covered 132 matched items (264 forms) on 93 cards. The [exploratory report](../../reports/D015/exploratory.json) records 21 disputed families, 19 unused pairs and 240 selected pairs. Only 184 of the selected 14,400 forms were displayed to reviewers. Agreement refers to cards. |
| Case support | Each D015 stem contributes five examples per case. Training and development use real forms only (480 and 120 per case). Test counts are 600 per case per side, or 480 in the crossed comparison. The [D016 report](../../reports/D016/results.json) also lists the earlier pilot counts under `pilot_support.Case`. |
| Corpus endings | The [development diagnostic](diagnostic.json) uses the last **up to** two characters. Its 264 distinct endings include three single-letter types. The separate test count is 3,736 tokens across 923 sentences. The 851 balanced tokens are a subset of that test. Cell minima reproduce the 421-correct ceiling without reconstructing token identities or scoring models. |

The six labels follow the [Turkish UD case definitions](https://universaldependencies.org/tr/feat/Case.html). Other labels such as `Ins` fall outside this task. The regular-stem checks cover [harmony across successive suffixes](https://www.laits.utexas.edu/phonology/turkish/harmony4.html) and [voicing alternations](https://www.laits.utexas.edu/phonology/turkish/turk_plosive1.html). A nominative can carry plural or possessive suffixes. Only an unpossessed singular nominative is bare in this design.

Public checks alone cannot reconstruct family membership. The [private data audit](../../reports/D015/data-audit.md) checks the saved split and regenerates the candidate pool and review cards without using individual votes. The [full replay](../expanded/README.md#private-replay) additionally needs the original votes and model inputs. The exploratory crossed panels differ from the separate development and test holdouts in the [original protocol](../../docs/RESEARCH_PROTOCOL.md). The D015 report retains `release: false`.

## Reproduction

For the full sequence including holdout and slide generation, see [D016](../../reports/D016/README.md). The compiled figures and table input are included. Run tectonic paper/verified/main.tex from the repository root or compile main.tex with IEEEtran in the supplied Overleaf archive.

The two Python checks require the original private D015 inputs and caches described in paper/expanded/README.md, Python 3.12, the matrix dependencies and the three exact local checkpoints. From the project root in PowerShell, download only the development file to the cache. Both scripts verify its SHA-256 before scoring. Aggregate output goes to standard output.

~~~powershell
$env:PYTHONPATH = "src"
$env:PYTHONUTF8 = "1"
$env:HF_HOME = (Resolve-Path .cache/hf).Path
$env:HF_HUB_OFFLINE = "1"
$env:OMP_NUM_THREADS = "4"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$url = (Get-Content -Raw configs/publication.json | ConvertFrom-Json).boun.url.Replace("ud-train","ud-dev")
curl.exe -fsSL $url -o .cache/tr_boun-ud-dev.conllu
python -B paper/verified/diagnostic.py
python -B paper/verified/transfer.py
~~~

The conference paper uses static TeX. Regenerating paper/expanded with its original build script does not change this edition. Keep the source corpora, private word inventory, individual decisions, derived vectors and predictions out of the distribution.
