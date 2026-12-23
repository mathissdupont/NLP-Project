# D015 · Reproduction and handoff

For the latest exploratory results see the [verification edition](../../paper/verified/README.md), [Turkish summary and source audit](../../paper/verified/Turkce-Denetim.pdf), and [D015 aggregate report](exploratory.json). The short review superseded the original proposal for this analysis. The remaining instructions describe the earlier proposal and should not be used to reconstruct the short review.

## Historical proposal

Start with [the Turkish briefing](akademik-rapor.pdf), then [the pilot](../D014/paper.pdf) and [its research supplement](addendum.pdf). The [protocol proposal](../../docs/D015.md) sets out assumptions requiring advisor review. Only D014 had model outcomes at the time of this proposal.

| File | Scope |
| --- | --- |
| sensitivity.json | Observed D014 case gaps per family, common-item diagnostic and prospective power grid |
| budget.json | D014 case diagnostic with fixed training counts, model parameters, 20 draws and their digest |
| inventory-summary.json | Checksums, candidate screening and tokenization measurements only |

## Public checks

From the repository root use Python 3.12 with the project dependencies. Install the matrix environment for optional power, endpoint and ML tests. No downloads are needed during the publication unit tests.

~~~powershell
$env:PYTHONPATH = "src"
$env:PYTHONUTF8 = "1"
python -m unittest discover -s tests -p test_publication.py
tectonic reports/D015/akademik-rapor.tex
tectonic reports/D015/addendum.tex
~~~

## Private historical checks

Use [the D014 environment](../../docs/D014.md) and the original, verified pilot run with all its vector caches and diagnostic outputs. Recomputed files use fresh paths. Compare with the tracked receipts. The matched experiment explicitly requires the historical run identifier. A fresh replication with a different run identifier needs a separately verified mapping.

~~~powershell
$run = "results/runs/expanded-d014/20261221T150517354489Z-24a78dd6"
$env:OMP_NUM_THREADS = "4"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
python -m turkish_morphology.publication.design $run --out .cache/d015-check/sensitivity.json
python -m turkish_morphology.publication.matched $run --out .cache/d015-check/budget.json
~~~

## Candidate workflow

Use a fresh, authorized workspace with the D014 split and the independent-v1 packet under data/processed. Local inputs include the two pinned [source registry](../../data/source_registry.json) files and the exact BOUN training file from [publication.json](../../configs/publication.json) under data/raw. Preload the three tokenizer revisions from configs/expanded.toml into the local Hugging Face cache. The generator uses a separate environment with jsonschema and requirements/publication.txt. The remaining commands use requirements/matrix-windows-py312.txt.

Run the generation, preflight and form steps only for a fresh build. The prepared matched-case-02 directory already contains these outputs. On the original machine use the existing forms subdirectory. Each person should have only their assigned HTML file. These private files include source tokens and candidates.

~~~powershell
python -m turkish_morphology.publication.inventory
$env:HF_HUB_OFFLINE = "1"
python -m turkish_morphology.publication.preflight
python -m turkish_morphology.publication.audit --out .cache/d015-check/inventory-summary.json
python -m turkish_morphology.publication.review forms
~~~

After two genuine exports, save their originals and compare without editing them. Use a fresh path for every follow-up. Agreement uses only paired responses, includes unsure as a third category and leaves kappa undefined when expected agreement is one. Missing answers and unresolved decisions block allocation. A split proposal never releases data.

~~~powershell
$dir = "data/processed/matched-case-02"
python -m turkish_morphology.publication.review compare "$dir/D015-A.jsonl" "$dir/D015-B.jsonl" --out "$dir/first-pass.json"
~~~

No command here authorizes scoring. After review and protocol registration a separate release and training workflow is needed. The endpoint function is tested on synthetic inputs. It expects externally verified test membership, model identity and predictions. Keep actual forms, annotations, model inputs and predictions outside Git.
