# Turkish case transfer across two inventories

[Six-page IEEE conference manuscript](main.pdf) · [Aggregate results](../../reports/D015/exploratory.json) · [Pilot methods](../ieee/README.md)

## Scope

The first study is the completed D014 pilot with 1,632 forms. The separate D015 exploratory study uses 14,400 forms. Neither the original pilot nor the pending candidate labels were overwritten. The D015 audit, sampling rule and results below supersede the exhaustive-review proposal for this exploratory run only.

| Stage | Observations |
| --- | --- |
| Screening | 280 candidate pairs, 16,800 forms |
| Human review | 132 matched items, 264 forms, grouped into 93 cards with two decisions per card |
| First pass | 51 of 69 flagged cards and 21 of 24 random cards accepted by both reviewers |
| Exclusions | 21 families with a split decision, including all three disputed sampled families |
| Selection | 240 of 259 remaining pairs by seeded ranking, 19 unused |
| Human coverage among selected forms | 184 of 14,400 forms from 65 families |
| Automatic checks only in the selected set | 14,216 forms |
| Partition | 96 training, 24 development, 120 test pairs with no pair crossing partitions |

Each rejection raised either an alternative case reading, lexical resemblance or a pronunciation concern. No reviewer decisions were imputed. A disagreement was sufficient to exclude a family from this experiment. Unflagged families without human decisions remained eligible for this exploratory run. The review arrangement changed from the original plan. The inclusion rule was selected after seeing the first-pass judgments and before model scoring. No full-data validation, expert certification or preregistration is claimed. Conditional intervals reflect variation across the sampled families for a fixed fitted probe.

## Rebuilding the manuscript

A standard IEEEtran installation can compile main.tex from this directory with the supplied figures. The Overleaf archive includes the generated TeX and figure PDFs. To regenerate from source at repository root, install ReportLab and run the following. The pilot figure files and sources are in paper/ieee. Edit the new study section in extension.tex. The build script writes the derived main, results and references files in paper/expanded.

~~~powershell
python paper/expanded/figures.py
python paper/expanded/build.py
tectonic paper/expanded/main.tex
~~~

## Private replay

Use Python 3.12 and the dependencies in requirements/matrix-windows-py312.txt. The exact local candidate manifest, earlier exclusion evidence, short review plan, form exports, original comparison and pinned model caches are necessary. Review logs and candidate text are excluded from the academic archive. All private outputs use fresh directories and filenames. Place the three unchanged exports in data/processed/matched-case-02/short-review-v1 with the filenames below. If the first comparison already exists, retain it.

~~~powershell
$env:PYTHONPATH = "src"
$env:PYTHONUTF8 = "1"
$env:HF_HOME = (Resolve-Path .cache/hf).Path
$env:HF_HUB_OFFLINE = "1"
$env:OMP_NUM_THREADS = "4"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$p = "data/processed/matched-case-02/short-review-v1"
if (-not (Test-Path "$p/ilk-tur.json")) {
  python -m turkish_morphology.publication.quick compare "$p/D015-Kisa-Samet.jsonl" "$p/D015-Kisa-Halil.jsonl" "$p/D015-Kisa-Fatmanur.jsonl" --out "$p/ilk-tur.json"
}
$r = "results/runs/d015-short-replay"
python -m turkish_morphology.publication.short_run $r prepare
python -m turkish_morphology.publication.short_run $r all
python -m turkish_morphology.publication.short_scores $r majority char char10 end2 end4 berturk berturk_last mbert mbert_last xlmr xlmr_last
python -m turkish_morphology.publication.short_report $r --out "$r/replay.json"
~~~

Only the model versions, solver settings and search grid are borrowed from configs/expanded.toml. The new allocation uses configs/publication.json and the fixed layers in short_run.py. The extractor verifies the first batch of each reduced encoder against the corresponding intermediate state of the complete model. It validates the tokenizer coverage of every input. The reporting command independently recomputes the confusion matrices and macro-F1 scores from the private prediction files. The aggregate JSON includes descriptive error slices. Only the BERTurk mean-pooling family contrast is designated primary. The other contrasts are exploratory and their nominal p-values are unadjusted. No multivariable regression or causal interpretation is claimed.
