"""Assemble a standalone IEEEtran source tree using the unchanged pilot manuscript."""
from pathlib import Path
from shutil import copyfile

out=Path(__file__).resolve().parent
src=out.parent/"ieee"


def text(name):
    return (src/name).read_text(encoding="utf8")


def save(name, content):
    (out/name).write_text(content, encoding="utf8", newline="\n")


for f in (src/"fig").glob("*.pdf"):
    copyfile(f,out/"fig"/f.name)
main=text("main.tex")
a=main.index(r"\begin{abstract}")
b=main.index(r"\end{abstract}")
main=main[:a]+r"""\begin{abstract}
We study how much evidence for Turkish grammatical case survives
root replacement in the last two letters of a word. In a pilot with
1,632 inflected forms, a classifier using only the last character and
bigram reached .969 macro-F1 on nonce nouns across six grouped folds.
We repeated the comparison on 14,400 separately generated forms from
240 matched root pairs with a targeted human audit. On 3,600 held-out
nonce forms, the two-character classifier scored .986. Probes on
mean-pooled BERTurk, multilingual BERT, and XLM-R scored .917,
.936, and .906, respectively. Pooling the last subword raised all
three scores to .977 or higher. Of the ending classifier's 50 errors, 46
involved bare stems. When we withheld suffix combinations while
matching training roots and size, its score reached 1.000. In this
restricted panel each final bigram mapped to a single case. The
results show why strong transfer to novel stems and suffix
combinations can coexist with reliance on short orthographic cues.
"""+main[b:]
main=main.replace("experiment to make the exploratory origin of the case analysis explicit.",
                  "experiment to make the exploratory origin of the case analysis explicit. "
                  "A second study balances the number of examples per case and tests "
                  "bundle exposure on the same training roots.")
save("main.tex",main)
results=text("results.tex").replace(r"\section{Discussion and Limitations}",
                                    "\\input{extension}\n\\section{Discussion and Limitations}")
results=results.replace("The generator preserves vowels","In the pilot, the generator preserves vowels")
results=results.replace("The 36 families also differ","The 36 pilot families also differ")
results=results.replace("on this inventory. It cannot establish generalization to an\nindependently sampled lexicon",
                        "on two curated inventories. It cannot establish generalization to an\nunrestricted lexicon")
results=results.replace("A classifier using the last letter and last bigram recovered Turkish\ncase with .969 macro-F1 on invented stems. The same two letters\nsurvived root substitution in 98.5\\% of matched items.",
    "The last letter and bigram yielded .969 macro-F1 in the pilot and .986 "
    "in the balanced evaluation. In both studies about 98.5\\% of final "
    "bigrams survived stem replacement.")
results=results.replace(r"\newpage","").replace(r"CC BY-SA 4.0. The code",r"""CC BY-SA 4.0. We used UD Turkish BOUN~\cite{boun,enhancements}
under the same license for local counts and screening. The code""")
save("results.tex",results)
extra=r"""\bibitem{boun} U. T\"urk et al., @@Resources for Turkish dependency parsing:
Introducing the BOUN Treebank and the BoAT annotation tool,''
\emph{Language Resources and Evaluation}, vol. 56, no. 1, pp. 259--307, 2022.
\bibitem{enhancements} B. Mar\c{s}an et al., @@Enhancements to the BOUN
Treebank reflecting the agglutinative nature of Turkish,'' arXiv:2207.11782, 2022.
\bibitem{zeyrek} O. Bulat, @@Zeyrek,'' version 0.1.3.
[Online]. Available: \url{https://github.com/obulat/zeyrek}
"""
save("references.tex",text("references.tex").replace(r"\end{thebibliography}",extra.replace("@@",chr(96)*2)+r"\end{thebibliography}"))
