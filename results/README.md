# Experiment artifacts

`runs/` holds local immutable run directories; `figures/` holds derived plots. Generated artifacts are initially ignored by Git. Promote reviewed aggregate tables/figures deliberately, with their input run IDs and generating command.

Archived empirical results and reproduction instructions are available in [D014](../reports/D014/), [D015](../reports/D015/), and [D016](../reports/D016/). The [technical audit summary](../docs/audits/TECHNICAL_AUDIT_SUMMARY.md) and [reproducibility matrix](../docs/audits/REPRODUCIBILITY_MATRIX.csv) distinguish verified results from remaining limitations.

The `prepare-run` utility records inputs with status `prepared`; it does not execute fitting or evaluation.
