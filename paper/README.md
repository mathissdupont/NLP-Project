# Manuscript workspace

`main.tex` is a venue-neutral English manuscript skeleton. `references.bib` contains six verified citations from ACL Anthology. No empirical results or publication claims have been inserted. Team names are listed for course identification; manuscript authorship order is not decided.

Suggested build with an installed LaTeX distribution, from `paper/`:

```text
latexmk -pdf main.tex
```

This requires `latexmk`, a PDFLaTeX-compatible distribution, and BibTeX. To check all entries, add `\nocite{*}` before `\bibliographystyle` in a temporary copy of the manuscript and rebuild. Select and verify a venue template only after deciding where to submit.

Writing leads and review responsibilities are in `docs/TEAM_PLAN.md`. Each result statement should trace to a frozen run and each external claim to a checked reference.
