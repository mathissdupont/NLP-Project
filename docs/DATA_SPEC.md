# Nominal dataset contract v0.1.0

The machine-readable contract is [nominal_record.schema.json](../src/turkish_morphology/resources/nominal_record.schema.json). Data files use UTF-8 JSON Lines: one record per line. No real dataset has been accepted yet.

| Field | Meaning |
| --- | --- |
| `schema_version` | `0.1.0` for this contract. |
| `id` | Globally unique example identifier within a dataset. |
| `root_id` | Stable identity for one root across its full paradigm. |
| `pair_id` | Matched real/nonce family; the partitioning and bootstrap unit. |
| `root` / `root_type` | Lowercase alphabetic NFC root string and `real` or `nonce`. |
| `surface` | Lowercase alphabetic NFC inflected word. |
| `segments` | Root followed by surface suffix segments; concatenation must equal `surface`. |
| `morphemes` | Canonical suffix IDs only, excluding the root, in application order. |
| `features` | The five targets below. |
| `split` | `unassigned`, `train`, `dev`, or `test`. |
| `validation_status` | `pending`, `accepted`, or `rejected`; acceptance comes from review. |
| `screening_status` | `not_applicable` for real roots; `pending`, `passed`, or `rejected` for nonce roots. |
| `source_id` | Key in `data/source_registry.json`. |
| `reviewers` | Names/IDs of actual reviewers; empty until review occurs. |
| `notes` | Ambiguities, screening evidence location, exclusions, or review context. |

## Targets

- `Number`: `Sing` or `Plur`, describing the noun.
- `Case`: `Nom`, `Acc`, `Dat`, `Loc`, `Abl`, or `Gen`.
- `Possession`: project-defined `Yes` or `No`.
- `Person[psor]`: `1`, `2`, or `3` when possessed, otherwise JSON `null`.
- `Number[psor]`: `Sing` or `Plur` when possessed, otherwise JSON `null`.

Canonical suffix IDs in the pilot are `PL`, one of `POSS_1SG`, `POSS_2SG`, `POSS_3SG`, `POSS_1PL`, `POSS_2PL`, `POSS_3PL`, and one of `ACC`, `DAT`, `LOC`, `ABL`, `GEN`. Nominative and singular nouns have no corresponding overt suffix ID. Use legal noun → plural → possessive → case order. Surface allomorphs remain in `segments`.

The initial contract requires `segments[0] == root` and `len(segments) == len(morphemes) + 1`; it therefore supports regular roots without stem alternation. A form such as `kitap → kitabı` needs explicit underlying-root/surface-stem alignment and a new contract version before admission. This restriction avoids silently conflating roots and surface stems.

## Pilot data handoff for #3 (proposal)

For the root-generalization pilot, `prepare-run` first validates the release
and then writes `pilot_handoff.json`. Its SHA-256 is in
`manifest.json → inputs.pilot_handoff`. Resolve each `example_id` to exactly
one dataset `id` under that dataset hash. Preserve JSONL record order in
every filtered list. Never sort the IDs or infer labels from their spelling.

- A pair must contain exactly one real and one nonce example **per complete
  five-feature bundle**, including nulls for inapplicable targets. Check both sides even in
  training pairs. A one-sided or duplicate reading stops pilot preparation.
  The ordinary release validator checks root membership separately.
- Exclude every unresolved analysis of an ambiguous isolated form before
  assembly. Remove the corresponding bundle from the paired paradigm too.
  Keep reasons and count losses. For example, `evin` admits both a genitive
  and a second-person possessed reading. A single stored row does not
  establish that its analysis is unique.
- `cache_ids` contains accepted real training IDs selected by
  `probe_training_records` and both sides of dev and test in dataset order.
  Nonce members of training pairs remain only in the dataset for audit.
- `tasks[feature].labels` follows schema enum order with JSON null removed.
  `tasks[feature].ids` partitions applicable IDs into the groups below.
  For example, `gölümüzden` has noun Number Sing, Case Abl, Possession Yes,
  Person[psor] 1 and Number[psor] Plur. An unpossessed noun contributes to
  three targets. It cannot enter either possessor task. Verbal agreement is
  outside this contract.

| ID group | Use |
| --- | --- |
| `fit` | Real training rows only, including vocabulary, scaling and majority counts |
| `dev_real` | Proposed selection set for regularization and any headline layer |
| `dev_nonce` | Paired diagnostic after selection |
| `test_real`, `test_nonce` | Paired evaluation after choices are locked |

Empty groups stay visible. An absent gold class has zero support and an
undefined class score. Report unsupported groups explicitly. A supported
class with zero predictions has F1 zero. The handoff alone cannot establish
adequate training support or authorize inspecting test scores.

## Validation levels

```powershell
python -m turkish_morphology validate-data data/examples/nominal.jsonl
python -m turkish_morphology validate-data data/processed/nominal-v0.jsonl --release
```

Ordinary validation checks schema, NFC text, segmentation, feature/morpheme consistency, duplicate IDs/surfaces, root identity, and cross-partition root/pair/surface leakage. It accepts pending/unassigned records for construction work.

Release validation additionally requires train/dev/test partitions, at least two distinct actual reviewer entries per record, acceptance, passed nonce screening, and source approval metadata. Pair inventories must contain exactly one real and one nonce root, including all their inflections. Split membership assigns root families; it does not itself authorize every record for fitting. Nonce members of training pairs remain audit records. `probe_training_records` selects accepted real-root training forms only.

These checks do not certify class balance, sample size, phonotactics, vowel harmony, corpus absence, composition-holdout coverage, or human-review quality. Those need separate documented audits.

Keep original reference sources unchanged in `data/raw/`; write derived records to `data/processed/`. Frozen split manifests belong in `data/splits/` and must list dataset version/hash, condition, seed, pair/root/example IDs, and holdout rules. Their construction is an assigned implementation task.

## Source scope for the pilot

The [registry](../data/source_registry.json) pins the download URLs, versions,
license evidence, permitted uses and SHA-256 digests checked on 2026-12-14.
Here `approved_for_research` permits local use within the listed role.
`record_root_types` limits which records may cite that source at release.
These decisions are subject to team review in #4. They grant no human
validation of a candidate or permission to publish a dataset.

| ID | Pilot use | Limits |
| --- | --- | --- |
| `ud-tr-gb` | Select candidate noun lemmas and search all word forms and lemmas in UD Turkish GB. Credit Çağrı Çöltekin and the grammar examples of Göksel and Kerslake (2005). | A grammar sample has limited lexical coverage. The upstream filename contains “test” but this is reference data only. Preserve attribution and comply with CC BY-SA 4.0 for adaptations. |
| `zemberek-master` | Search headwords in the Zemberek-NLP master dictionary. | Lookup only. This file omits other dictionaries and does not enumerate inflections. Do not use as the record source. |
| `pilot-nonce-v1` | Author new candidates under the pairing rules below. | Keep the link to the real member and its source. Withhold publication pending rights review. |
| `illustrative-readme` | Staging examples only. | Ineligible for research. |

Keep raw bytes local. Any change of source, hash or screening method requires
a new version, a terms check and a fresh screen of the complete inventory.
For a public release, document changes, contributors, license compatibility
and required notices separately. Do not copy corpus sentences or dictionary
entries into logs.

## Candidate pairs

1. Take lowercase Turkish common noun candidates from integer-ID UD tokens
   with `UPOS=NOUN`. Save the source ID, sentence ID, token ID and original
   lemma. Verify the lemma is an independent simple noun. UD lemmas may
   point to a derivational base. Reconstruct labels independently for each
   generated form. Use NFC and the Turkish alphabet, with `I → ı`, `İ → i`.
2. Stratify regular stems by final vowel class (a/ı, e/i, o/u, ö/ü) and
   ending (vowel, voiceless consonant, other consonant). Exclude proper
   names, abbreviations, compounds with inherent possession, exceptional
   harmony, vowel loss, gemination and stem changes such as kitap → kitabı.
   Check the actual paradigm before admitting a final stop.
3. For each eligible stem preserve its vowel/consonant pattern, length,
   last vowel and ending class. Replace one or more consonants with
   different Turkish consonants, preserving the final voicing class.
   Use a seeded generator and log its version, seed, input order, edits,
   attempt number and rejection reason by pair ID. Reject unchanged forms,
   impossible clusters, repeated roots and transparent words or names.
   If no plausible match exists, replace the pair. Report losses by stratum.
4. Build the same bundles on both roots before splitting. Keep a log of
   excluded variants. For an ambiguous member drop the corresponding bundle
   on both sides, then recount support. Do not invent readings to fill gaps.

## Annotation guide for regular nouns

Read from left to right, updating harmony after **each** suffix. `A` is
`a` after a back vowel, `e` after a front vowel. `I` is `ı, i, u, ü` after
`a/ı, e/i, o/u, ö/ü` respectively. `D` is `t` immediately after
`ç f h k p s ş t` and `d` elsewhere. Attach buffers to the following
suffix in the same segment.

| Slot | Rule | Check |
| --- | --- | --- |
| Noun number | Singular has no suffix. Plural adds `lAr`. | göl-ler, okul-lar |
| Possessor 1SG / 2SG | After consonants use `Im / In`, after vowels `m / n`. | ev-im, masa-n |
| Possessor 1PL / 2PL | After consonants use `ImIz / InIz`, after vowels `mIz / nIz`. | göl-ler-imiz, masa-nız |
| Possessor 3SG | Use `I` after consonants and `sI` after vowels. | masa-sı |
| Possessor 3PL | A singular noun takes `lArI`. After noun plural the surface only has one `lAr`, followed by `I`. | ev-leri and ev-ler-i coincide. Exclude unresolved readings. |
| Case | Nom has no suffix. Acc `I` and Dat `A` take initial `y` after vowels. Gen `In` takes initial `n` after vowels. Loc `DA`, Abl `DAn`. | masa-yı, masa-ya, masa-nın, taş-ta, göl-ler-imiz-den |
| Case after 3rd person possession | Use `nI, nA, nDA, nDAn, nIn` for Acc, Dat, Loc, Abl, Gen respectively. | masa-sı-na, masa-sı-nda |

These examples illustrate rules only. For each surface enumerate competing
analyses **before** selecting a subset of bundles. For example, `evi` can be
Acc without possession or Nom with a 3SG possessor, and `evin` can be Gen or
a 2SG possessed nominative. Neither intended meaning nor context from the
source resolves an isolated-word collision. Exclude all conflicting readings.
This can leave 3PL possessor support empty. Flag the class in the pilot
audit and discuss scope before freezing the task. A larger sample alone
cannot resolve systematic syncretism.

Derive `Possession` from the presence of a possessive suffix. It is a
project label. Set both possessor fields to null only for unpossessed
forms. Preserve noun number separately even for a plural possessor.

## Offline screening and evidence

From the repository root, save each external registry `location` unchanged
as `data/raw/tr_gb-ud-test.conllu` and `data/raw/master-dictionary.dict`
respectively. Run on the pending inventory with a fresh output path.

```sh
python -m turkish_morphology.data.screening data/examples/nominal.jsonl data/raw/tr_gb-ud-test.conllu data/raw/master-dictionary.dict data/processed/example-screen.jsonl
```

Replace the example and output paths for #5. The command checks staging
validation and source hashes before writing. It never overwrites a log.
For `tr-exact-v1`, count exact NFC Turkish-lowercase matches once per
integer-ID token across FORM or LEMMA, and once per dictionary entry
against its first whitespace-delimited field. No substring, accent folding
or analyzer expansion is performed.

Each JSONL row records `method`, `pair_id`, `root_id`, `example_id` (null for
root queries), `field` (root or surface), normalized `query`, screening
`source_id`, `version`, `sha256` and integer `hits`. Keep one query per nonce
root and one per candidate surface, even for the bare form, in both sources.
Check for exactly twice the sum of distinct nonce roots and nonce records,
with every expected key present once. Save input and log hashes, UTC time
and code revision in the review log. Link them from record `notes`.

Any hit rejects that nonce candidate and requires a new match and rescreen.
A missing check, invalid input or failed lookup leaves the candidate pending.
Zero hits mean only that these resources returned no exact match. They
cannot establish absence from Turkish usage or encoder pretraining.

## Independent review and disagreements

Two Turkish-speaking team members independently reconstruct segments,
canonical IDs and all five features from the isolated form. Each checks
plausibility, possible alternative readings, source evidence, pair matching
and all screen rows. Record one decision per reviewer and example in a
local versioned JSONL log with `example_id`, `pair_id`, `reviewer_id`,
`timestamp_utc`, `segments`, `morphemes`, `features`, `evidence_ref`,
`decision` (accept, reject or unsure) and `reason`. Preserve initial votes
for agreement measurement.

Keep disagreements pending. Compare analyses in a joint session and append
the outcome, participants and rationale. Recheck edits independently and
rescreen changed candidates. Exclude unresolved items with reasons. Only
two distinct actual reviewers agreeing on the final record may set
`accepted` and, for a fully checked nonce, `passed`. Record their IDs.
Automated checks never confer either status. The release validator checks
metadata, so reviewers must still reconcile the evidence logs before freeze.
