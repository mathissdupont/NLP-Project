# Turkish case transfer · verification edition

The [eight-page manuscript](main.pdf) updates the [earlier six-page study](../expanded/README.md). The [Turkish briefing](Turkce-Denetim.pdf) maps each original reference to its current number. New references 6–8 cover closely related studies. All three sources were located through a targeted literature search. This search cannot establish priority.

## Evidence and limits

- Table I uses the archived D014 scores in reports/D014/paired.csv. The pooling and segmentation controls use controls.csv and fragmentation.csv. These historical results were checked against the archived summaries.
- The D014 six-fold analysis, ending-width ablations, matched-budget comparison and 10,000 family resamples reproduced the stored results in reports/D015/{crossfit,endings,budget,conditional}.json. Training used stored representations.
- D015 re-fits used the private fixed split, reviewed inputs and original vector caches. All 11 prediction files and 11 metric files agreed with the originals. The report matched reports/D015/exploratory.json. Table IV and the last two figures use these aggregates. The private review and pilot history are documented in paper/expanded/README.md.
- diagnostic.json adds error counts by suffix status, ending collisions, and an exploratory paired t interval for the difference between the two-character model and the selected mBERT last-subword probe. The interval conditions on fitted models and has no multiplicity correction. The panel subset in this file uses the main fit. For both crossed fits use exploratory.json.
- Table V uses transfer.json. We extracted new representations for isolated noun tokens from [UD Turkish BOUN development data](https://github.com/UniversalDependencies/UD_Turkish-BOUN/blob/09521f40c90904df85524b8e0b43afba6e4c7823/tr_boun-ud-dev.conllu), version 09521f40, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The BOUN training file was previously used in screening and counting. We first inspected the ending baseline on the development data, then evaluated all nine methods on the same alphabetic subset. No BOUN labels were used for fitting or tuning. All checkpoint identifiers appear in configs/expanded.toml. The [D016 follow-up](../../reports/D016/README.md) then evaluated the test split separately. Table VI and the paired family plot come from that analysis.
- The new check is exploratory. Exact lemma exclusion does not eliminate pretraining overlap. Coverage is limited to alphabetic UD syntactic words in six cases. Repeated forms count as separate observations. We do not infer independent token-level replication. No individual vote was synthesized or changed.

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
