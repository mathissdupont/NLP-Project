# What a successful nominal probe can establish

Draft for #16, prepared on 2026-12-17. The three studies below address probe capacity, information and sample efficiency. Full citations appear in [references.bib](../paper/references.bib). This comparison uses published evidence only. Reuse of Penn Treebank, UD treebanks, model weights or code would require separate checks of the relevant terms.

## Memorization under type overlap

[Hewitt and Liang, EMNLP-IJCNLP 2019](https://aclanthology.org/D19-1275.pdf), pp. 2736–2738, Table 1. The authors use English Penn Treebank parsing splits and ELMo representations for part-of-speech tagging and dependency edge prediction. A control assigns consistent random behavior to a word type. On the development set, their default two-hidden-layer POS probe reaches 97.3% linguistic accuracy and 93.2% control accuracy. A probe able to recover arbitrary assignments can achieve a high linguistic score with considerable capacity for memorization.

**Implication for RQ1 and RQ4.** Our nominal inventory has one row per surface. Randomizing labels on held-out root pairs would ask for an arbitrary value on a previously unseen type. Poor performance there would say little about memorization. Use a separate diagnostic with repeated observations of the same types across partitions, one seeded assignment per normalized type and a matched linguistic task on that split. Report type overlap and compare both tasks with majority. Repeating identical isolated inputs tests lookup capacity only. Keep these observations out of the transfer experiment and its tuning loop.

## Information and the probe family

[Pimentel et al., ACL 2020](https://aclanthology.org/2020.acl-main.420.pdf), §§5.2–6.2 and Table 1, pp. 4615–4616. Across eleven languages in UD 2.5, the authors compare multilingual BERT with fastText and one-hot controls for POS and dependency labeling. They select neural probes by validation cross-entropy and estimate conditional entropy on test data. In the Turkish POS row, estimated information gain changes sign with the control. This makes the choice of reference representation consequential.

**Implication for RQ2 and RQ5.** Our regularized logistic models measure how readily a linear decision boundary separates classes given this training budget. Interactions between representation coordinates can escape this probe. A low score leaves nonlinear recovery open. A high score establishes decodability under this protocol. It cannot establish causal use, human-like rule learning or independence from pretraining exposure. Macro-F1 on isolated words cannot be interpreted as an estimate in bits.

## The cost of learning a diagnostic

[Voita and Titov, EMNLP 2020](https://aclanthology.org/2020.emnlp-main.14.pdf), §§3.1–3.2 and Table 1, pp. 187–188. Their English Penn Treebank study compares ELMo layers on POS and random type labels using the traditional parsing partitions. They evaluate an MLP with variational and online coding. Layers 1 and 2 are close in POS test accuracy, while online label codes require 96 and 115 kbits respectively. The coding protocols expose differences in learning cost that a terminal score can obscure.

**Implication for RQ2 and RQ3.** Report training family counts, class support and the shared regularization budget alongside layer scores. Sparse feature combinations can be difficult because of limited supervision. A future learning curve should add complete families at each step. Our current classifier search does not compute description length.

## Choice of uncertainty unit

Each root supplies many correlated inflections. Both sides share the same feature bundles and matching constraints. Sampling individual words would treat spelling and suffix variants from one family as independent evidence. In #19, draw pair IDs with replacement, keep all forms and multiplicities, and compute real minus nonce macro-F1 on the same draw. Preserve the same resample across compared layers and models. Separate the conditional bootstrap interval from variation across training seeds. The two-pair pilot test partition is for checking the procedure only.
