# Literature review matrix

The [data-method notes](#data-method-notes) record checks against the published papers. Draft notes still need team review. The lead column assigns responsibility and does not certify individual reading.

| Work | Why it matters | Initial lead | Reading status | Question to resolve |
| --- | --- | --- | --- | --- |
| [Ismayilzada et al., 2025](https://aclanthology.org/2025.naacl-long.59/) | Morphological compositional generalization, including Turkish and novel roots | All three | [Draft](#ismayilzada-et-al-2025) | How much of the surface pattern should a matched pair share? |
| [Liu and Hulden, 2022](https://aclanthology.org/2022.acl-short.84/) | Wug tests and training lemma diversity | Halil | [Draft](#liu-and-hulden-2022) | How many independent roots support each label? |
| [Goldman et al., 2022](https://aclanthology.org/2022.acl-short.96/) | Inflection accuracy under lemma overlap | Halil | [Draft](#goldman-et-al-2022) | Can a related family reach the probe through another form? |
| [Kodner et al., 2022](https://aclanthology.org/2022.sigmorphon-1.19/) | Novel feature sets and Turkish errors | Halil | [Draft](#kodner-et-al-2022) | Which holdouts recombine supported components? |
| [Hewitt and Liang, 2019](https://aclanthology.org/D19-1275/) | Control tasks and probe memorization | Samet | [Draft](PROBING_REVIEW.md) | How should the word-type-overlap control be separated from root-disjoint evaluation? |
| [Pimentel et al., 2020](https://aclanthology.org/2020.acl-main.420/) | Information-theoretic interpretation of linguistic probing | Samet | [Draft](PROBING_REVIEW.md) | What claim does a linear probe support, and which information can it miss? |
| [Voita and Titov, 2020](https://aclanthology.org/2020.emnlp-main.14/) | Description length and sample efficiency | Samet | [Draft](PROBING_REVIEW.md) | Can similar accuracies conceal different learning costs? |
| [BERTurk documentation](https://huggingface.co/dbmdz/bert-base-turkish-cased) | Turkish checkpoint and pretraining provenance | Fatmanur | To read | Which exact model/tokenizer revisions and data assumptions will we record? |
| [mBERT documentation](https://huggingface.co/google-bert/bert-base-multilingual-cased) | Multilingual BERT checkpoint | Fatmanur | To read | How do vocabulary and segmentation differ from BERTurk? |
| [XLM-R documentation](https://huggingface.co/FacebookAI/xlm-roberta-base) | Multilingual XLM-R checkpoint | Fatmanur | To read | How do tokenizer behavior and pretraining differences affect interpretation? |
| [Turkish-GB feature inventory](https://universaldependencies.org/treebanks/tr_gb/index.html) | Turkish feature names and possessor distinctions | Halil | Feature sample checked | Can an annotated lemma be used directly as a nominal stem? |
| [Zemberek-NLP](https://github.com/ahmetaa/zemberek-nlp) | Morphological analysis/generation tooling | Halil | Dictionary scope checked | What additional evidence would a full analyzer provide? |

For each paper add a short note containing: full citation; task and languages; data/source/license; models; splits; baselines; main evidence; limitations; relevance to RQ1–RQ5; exact page/section for any claim we cite. Distinguish the authors' findings from our interpretation. Add verified BibTeX to `paper/references.bib`.

Before writing a novelty claim, expand searches to encoder probing, Turkish morphological representation, nonce-word evaluation, subword segmentation, and compositional splits. Record search date/terms and closely related work here.

## Data method notes

On 2026-12-14 we followed the NAACL paper's references and searched the
[ACL 2022](https://aclanthology.org/events/acl-2022/) and
[SIGMORPHON 2022](https://aclanthology.org/volumes/2022.sigmorphon-1/)
listings for “Wug Test”, “lemma overlap” and “Task 0” on morphological
inflection. This targeted review informs data design. It leaves the broader
novelty search above open. Each heading below links to the paper through
its title. Full author lists and venue metadata are in
[references.bib](../paper/references.bib), checked against ACL Anthology.

### Ismayilzada et al. (2025)

[Evaluating Morphological Compositional Generalization in Large Language Models](https://aclanthology.org/2025.naacl-long.59.pdf).
NAACL, pp. 1270–1305. `ismayilzada2025morphology`.

**Reported method and evidence.** Sections 3.2–3.3 (pp. 1272–1273) describe
Turkish and Finnish tasks. The authors segment Bilkent Turkish Writings
with an analyzer, use heuristics and manually settle ambiguous segmentations
(Appendix D, pp. 1285–1286). The Turkish suite has 1,049 samples, 477
distinct roots and one to seven affixes (Table 2 and §3.3). Finnish examples
come from mC4. Appendix B (p. 1284) describes retaining the last Turkish
vowel and consonant and resampling earlier letters by type and frequency.
The authors add a prefix in a short-root edge case.

The model receives a root and affixes to generate a word or judge a proposed
combination. In the novel-root condition the original root supplies a
definition. Section 4 and Appendix C compare GPT-4, Gemini, Qwen and Aya
(Aya only for Turkish) with random and, for judgments, majority baselines.
Prompts include one, three or five examples matched on morpheme count.
For Turkish five-shot English prompts, GPT-4 production accuracy was
54.2% on original roots and 43.9% on nonce roots. Judgment coherence was
76.6% and 51.4% respectively (Table 8, p. 1291). Coherence requires all
judgments for one item to be correct. Section 5.1 (p. 1275) reports
different complexity trends for coherence and macro-F1.

**Interpretation for RQ1, RQ3 and RQ4.** A shared stem ending controls
suffix choice but can expose spelling cues. Prompt definitions and supplied
affixes also give the model information unavailable in isolated-word
probing. Those accuracy gaps cannot serve as probe baselines.

| Design choice | NAACL 2025 | Proposed comparison here |
| --- | --- | --- |
| Data | Attested examples include derivation and inflection. | Generate regular nominal paradigms. Keep canonical IDs and surface segments separate. |
| Novel roots | Substitute roots with compatible endings and supply definitions. | Match length, last vowel and ending class. Screen roots and inflections. Supply only the inflected word. |
| Evaluation split | Original versus substituted items with in-context examples. | Fit on real forms only. Partition by matched pair. Test familiar bundles on unseen roots separately from held-out bundles on unseen roots. |
| Outcome | Production and grammaticality judgments. | Report per-feature macro-F1 and paired gaps by layer with character and fragmentation controls. |

### Liu and Hulden (2022)

[Can a Transformer Pass the Wug Test? Tuning Copying Bias in Neural Morphological Inflection Models](https://aclanthology.org/2022.acl-short.84.pdf).
ACL short papers, pp. 739–749. `liu-hulden-2022-transformer`.

**Reported method and evidence.** Sections 2–3 (pp. 740–742) compare
character-level Transformer generation from lemma and tags with and without
copying or hallucination augmentation. For six 2018 CoNLL–SIGMORPHON
languages, including Turkish, they train on UniMorph paradigms of 100
frequent lexemes disjoint from the original development and test lexemes.
For six Niger-Congo languages from the 2020 task, they split reconstructed
tables 7:1:2. Figure 3 and §4 (pp. 742–743) report augmentation gains in
all languages. Substring augmentation does not win every comparison,
including Turkish.

**Interpretation for RQ1 and RQ4.** A held-out natural lemma and a screened
artificial stem test different kinds of novelty. The 2018 comparison also
changes training diversity and size. Record root counts alongside form
counts, keep the fitted probe identical across paired evaluations and
compare a character baseline. Generation requires copying, which our label
classifier need never do.

### Goldman et al. (2022)

[(Un)solving Morphological Inflection: Lemma Overlap Artificially Inflates Models' Performance](https://aclanthology.org/2022.acl-short.96.pdf).
ACL short papers, pp. 864–870. `goldman-etal-2022-un`.

**Reported method and evidence.** Section 4 (pp. 866–867) compares the
SIGMORPHON 2020 form split across 90 languages with random assignment of
whole inflection tables in 70/10/20 proportions. Table 1 (p. 866) gives
mean exact-match accuracy of 0.88 on the form split and 0.58 on the lemma
split across DeepSpin-02, CULing, a Transformer baseline and an LSTM
baseline. Mean edit distance increases from 0.27 to 1.18. The new training
sets average 3.5% fewer examples (§4).

**Interpretation for RQ1.** A split by surface ID alone leaves related
forms available for fitting. Group real and derived nonce families, audit
normalized roots and surfaces across partitions, and report actual counts.
Their aggregate generation effect does not predict the magnitude or cause
of a Turkish feature-classification gap.

### Kodner et al. (2022)

[SIGMORPHON–UniMorph 2022 Shared Task 0: Generalization and Typologically Diverse Morphological Inflection](https://aclanthology.org/2022.sigmorphon-1.19.pdf).
SIGMORPHON, pp. 176–203. `kodner-etal-2022-sigmorphon`.

**Reported method and evidence.** The shared task covers 33 languages,
including Turkish data from Wiktionary (p. 176 and Table 4). Sections 4–5
(pp. 182–184) partition lemma-to-form generation by whether the lemma and
the full feature set occur separately in training. Six submissions compete
alongside character Transformer and non-neural baselines. Across systems,
seen feature sets yield higher accuracy. For example, CLUZH averages
77.790% versus 39.417% for seen versus novel feature sets in the small
condition (Table 7, p. 186). Section 8.6 (p. 189) identifies Turkish
harmony, voicing and case errors.

**Interpretation for RQ3 and RQ4.** Comparing all seen and unseen feature
sets pools different lemma-overlap conditions. Hold roots out on both
sides. Verify every withheld bundle is absent from training while each
component label and morpheme occurs there. Use separate development and
test holdouts and report support by allomorph. Errors involving stem
alternation lie outside the initial regular-stem contract.

## Reuse and contribution boundaries

The four source repositories below were checked on 2026-12-14. Their root
READMEs did not establish a blanket data license and no root file named
`LICENSE` was found in those checks. A paper citation or available download
does not establish permission to republish underlying data.

| Paper | Materials checked | Decision |
| --- | --- | --- |
| Ismayilzada et al. | [morph-gen](https://github.com/mismayil/morph-gen) | Cite the matching idea. Do not import the suites, Bilkent writings or mC4 text. |
| Liu and Hulden | [transformer-wug-test](https://github.com/LINGuistLIU/transformer-wug-test) | Compare split designs only. Verify individual UniMorph and shared-task sources before any reuse. |
| Goldman et al. | [LemmaSplitting](https://github.com/OnlpLab/LemmaSplitting) | Use the grouping rationale. Generate independent manifests. |
| Kodner et al. | [2022InflectionST](https://github.com/sigmorphon/2022InflectionST) | Cite the overlap categories. Language-specific source rights would need separate checks. |

For the pilot, the [Turkish GB metadata](https://github.com/UniversalDependencies/UD_Turkish-GB/blob/09385650513c9f7596d2ccc0f9e4acd3a0322f4d/README.md)
lists CC BY-SA 4.0. Sentence GK05-0001, token 4 illustrates separate noun
and possessor number and a verbal base under a nominal token. Review each
stem before generation. The [Zemberek repository license](https://github.com/ahmetaa/zemberek-nlp/blob/86304da6e1231fbbc8672099cf6215f13168c771/LICENSE)
is Apache 2.0. Restrict the proposed dictionary use to local lookup.
A headword miss cannot rule out a valid inflection or pretraining exposure.

**Proposed contribution for team review.** Test how well nominal labels
transfer across matched Turkish roots and unseen combinations in frozen
encoders. These papers already motivate nonce substitution, lexical
separation and feature holdouts. They leave layer-wise accessibility (RQ2)
and the same-item BERTurk, mBERT and XLM-R comparison (RQ5) open for this
protocol. A claim of priority would require a broader encoder review.

## Encoder and tokenization review (#15)

Source check: 2026-12-17. Inspected primary ACL PDFs and their Anthology BibTeX,
plus checkpoint model cards. Discovery terms/topics: BERT fixed layer features;
multilingual BERT vocabulary overlap; XLM-R vocabulary and language capacity;
subword segmentation and morphology. This targeted review is not an exhaustive
novelty search. Samet's scientific cross-review remains pending.

| Work | Exact claim locator (printed pages) | Evidence type | Project implication |
| --- | --- | --- | --- |
| [Devlin et al. (2019), BERT](https://aclanthology.org/N19-1423/) | §3, pp. 4173–4174; §5.3 and Table 7, p. 4179 | Model and representation experiments | Compare layers rather than assume the last is best. |
| [Pires et al. (2019), How Multilingual is Multilingual BERT?](https://aclanthology.org/P19-1493/) | §2, pp. 4996–4997; §3.1–3.2, pp. 4997–4998 | Cross-lingual transfer and vocabulary controls | Lexical overlap and transfer are separate measurements. |
| [Conneau et al. (2020), XLM-R](https://aclanthology.org/2020.acl-main.747/) | §3, pp. 8441–8442; §5.1, pp. 8443–8444 | Pretraining specification and capacity ablations | Vocabulary, corpus and capacity confound checkpoint comparisons. |
| [Sennrich et al. (2016), Subword Units](https://aclanthology.org/P16-1162/) | §3–3.2, pp. 1716–1718 | Segmentation method and translation experiments | Learned pieces must not be labeled as morphemes. |

### Devlin et al. (2019)

The paper specifies bidirectional Transformer pretraining with WordPiece (§3).
Its fixed-feature NER comparison varies which hidden layers feed a classifier
(§5.3, Table 7). That evidence motivates retaining every layer, including the
embedding output, for RQ2. It does not establish which layer or pooling rule is
best for Turkish nominal features: the task, language, contextual input and
classifier differ. We therefore keep mean pooling as the protocol default
and select any headline layer using development data. Dataset redistribution
terms must be checked at the original benchmark sources before reuse; no paper
data are imported here.

### Pires et al. (2019)

The study fine-tunes mBERT for cross-lingual NER/POS transfer (§2); §3.1–3.2
examines lexical overlap and transfer across scripts. Transfer is not explained
solely by shared vocabulary in their experiments. This motivates measuring
tokenization separately for RQ4–RQ5. It does not demonstrate Turkish nonce
inflection generalization, nor equivalence between cross-language transfer and
our within-language real-to-nonce condition. Their shared WordPiece vocabulary
and Wikipedia pretraining description are relevant provenance, not a matched
control for BERTurk. We reuse no benchmark data; original corpus terms would
need a separate source-registry entry.

### Conneau et al. (2020)

XLM-R uses multilingual masked-language modeling and filtered CommonCrawl;
§3 specifies SentencePiece with a unigram model and a 250K vocabulary. §5.1
studies language coverage versus model capacity. These are reasons to report
corpus, segmentation and capacity jointly in RQ5. The paper's transfer
benchmarks do not measure our Turkish real/nonce targets. Comparing released
checkpoints cannot isolate a causal effect of multilinguality because these
factors change together. We use the base checkpoint and fixed commits, rather
than treating all published XLM-R scores as base-model evidence. No CommonCrawl
data are redistributed by this work.

### Sennrich et al. (2016)

The paper compares subword segmentation for English–German/Russian translation;
§3 discusses segmentation and §3.2 adapts frequency-based BPE merges. This
supports recording subword pieces separately from linguistic segmentation for
RQ4. Its translation evidence does not show that pieces recover Turkish
morphemes. BPE is background here: XLM-R's cited setup uses SentencePiece
unigram, and BERT uses WordPiece; these algorithms must not be conflated.
We will retain original-character offsets, piece counts and exclusions for
each checkpoint and examine common eligible examples. We import no WMT data
or their licenses into the project.

### Checkpoint documentation versus research evidence

The [BERTurk card, “Stats”](https://huggingface.co/dbmdz/bert-base-turkish-cased#stats)
describes Turkish OSCAR, Wikipedia, OPUS and an additional supplied corpus.
This is maintainer documentation of provenance, not a controlled comparison
showing a monolingual advantage. The [mBERT card](https://huggingface.co/google-bert/bert-base-multilingual-cased)
and [XLM-R card](https://huggingface.co/FacebookAI/xlm-roberta-base) identify the
released artifacts; the papers above provide separate experimental evidence.
Exact project model/tokenizer commits are in `configs/pilot.toml`, with prior
verification recorded in `docs/ISSUE_7_VALIDATION.md`. Current card reading does
not re-verify those historical weight bytes or imply three-model inference.

### Consequences for the comparison

Checkpoint rankings jointly reflect pretraining text, language sampling,
vocabulary, segmentation, architecture, parameter allocation and training
budget. Equal hidden size does not equalize total parameters. Pairwise model
scores therefore describe these checkpoints under our protocol; they cannot
attribute an effect to language count, tokenizer choice or morphological
composition alone. Orthographic matching also cannot guarantee equal
fragmentation. Planned surface baselines, layer 0, random encoders and common
eligible-ID comparisons narrow interpretation; none has produced research
scores yet. Tokenizer offsets establish text alignment, not morpheme alignment.
