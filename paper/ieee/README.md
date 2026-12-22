# How Much of Turkish Case Can Be Read From the Last Two Letters?

The conference manuscript uses IEEEtran in conference mode. The paper reports a completed exploratory analysis of 1,632 forms from 36 real–nonce root pairs. Every family supplies out-of-fold test predictions once. No pending inventory or new human judgments enter the analysis.

## Files and reproducibility

- The [current manuscript](../verified/main.pdf) includes this pilot. To rebuild the historical pilot, generate its seven figures before compiling main.tex. All citations are included in references.tex.
- From the source root, run the commands below with Python 3.12, NumPy and ReportLab installed. The family resampling and figures require only the aggregate reports. The full experimental runs require authorized access to the original private pilot, predictions, and frozen encoder caches.
- The archived D014 test split underlies Table I, the layer and pooling comparisons, and the matched training-size diagnostic. Table II uses crossfit.json. Table III uses conditional.json. The width experiment uses endings.json. The original model revisions and solver settings are in configs/expanded.toml.

~~~powershell
python paper/ieee/robustness.py
python paper/ieee/figures.py
tectonic paper/ieee/main.tex
~~~

## Recomputing the case experiments with the original run

Use the pinned matrix dependencies in requirements/matrix-windows-py312.txt. The three commands validate the original D014 run. Output paths must be new. Select the same number of CPU threads to minimize numerical differences.

~~~powershell
$env:PYTHONPATH = "src"
$env:PYTHONUTF8 = "1"
$env:OMP_NUM_THREADS = "4"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$run = "results/runs/expanded-d014/20261221T150517354489Z-24a78dd6"
python -m turkish_morphology.publication.crossfit $run --out cv-replay.json
python -m turkish_morphology.publication.endings $run --out widths-replay.json
python -m turkish_morphology.publication.matched $run --out budget-replay.json
~~~

The reanalysis is exploratory. Development selection is repeated per fold. Root folds share training words, so the family resampling ranges describe sensitivity conditional on these predictions. All outputs are aggregate measurements. No redistribution of the underlying treebank, individual review exports, or model weights is included.
