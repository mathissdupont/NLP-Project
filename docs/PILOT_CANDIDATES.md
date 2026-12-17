# Nominal pilot candidates for issue 5

**Pending review.** This is an integration sample. The source decisions in
[#4](https://github.com/mathissdupont/NLP-Project/issues/4) have merged.
Independent linguistic reviews are pending. No observations have been accepted or split.
Use the [offline forms and release procedure](PILOT_REVIEW.md).

## Reproduce locally

Use the foundation environment in [CONTRIBUTING.md](../CONTRIBUTING.md).
Download the two exact registry files as described in
[DATA_SPEC.md](DATA_SPEC.md#offline-screening-and-evidence). Keep raw sources,
generated records and reviewer identities outside Git. The builder verifies
both file hashes, then resolves the ordered sentence and token coordinates
in [pilot_roots.json](../configs/pilot_roots.json).

```sh
python -m turkish_morphology.data.pilot data/processed/pilot-v1
python -m turkish_morphology validate-data data/processed/pilot-v1/candidates.jsonl
python -m unittest discover -s tests
```

Use a fresh directory for every build. Compare `file_sha256` across clean
runs of the same revision. The manifest includes a timestamp and Git state,
so its own bytes may differ. A release check must fail on this pending set.
Do not substitute this file for the training dataset in the pilot config.

## Construction and resulting counts

The 2026-12-14 local build used seed 42 and 12 hand-selected UD Turkish GB
noun coordinates, one for each combination of four vowel classes and three
ending types. Source attribution goes to Çağrı Çöltekin, with grammar
examples from Göksel and Kerslake (2005), CC BY-SA 4.0. See the
[registry](../data/source_registry.json) for source revisions and use limits.
The generated forms have new project annotations.

- Replace consonants immediately before vowels using a SHA-256 digest of
  seed, lemma, attempt and zero-based character position. This preserves
  vowels, length and final consonants. It can also make paired stems
  unusually similar. Human checks for stems, names and pronounceability
  remain necessary.
- Check the root and every distinct generated surface in both pinned
  resources, including forms that might later be excluded. Of 13 attempts,
  one in the back-rounded, voiceless stratum had a dictionary hit. Its
  replacement passed exact lookup. All 12 strata remain represented.
- Generate 84 analyses per root from two noun numbers, seven possession
  patterns and six cases. Count competing analyses **before** restricting
  the review set. Remove a bundle from both paired roots if either surface
  has multiple analyses. Cross-root duplicate surfaces stop the build.
- Across 1,008 pair/bundle combinations, 432 were ambiguous and 412 further
  combinations lay outside the 17-bundle review panel in
  [pilot.py](../src/turkish_morphology/data/pilot.py). The panel limits
  review volume while exercising all five targets and several suffix lengths.
  The remaining 164 combinations yield **328 pending records**. The final
  352 screen rows cover 12 nonce roots and 164 nonce surfaces in each of two
  sources. All returned zero exact hits. Exposure during pretraining is unknown.

| Label family | Pending counts per side (real and nonce separately) |
| --- | --- |
| Noun number | Sing 92, Plur 72 |
| Case | Nom 28, Acc 28, Dat 28, Loc 28, Abl 24, Gen 28 |
| Possession | Yes 88, No 76 |
| Possessor person | 1st 48, 2nd 28, 3rd 12 |
| Possessor number | Sing 40, Plur 48 |
| Possessor bundle | 1SG 24, 2SG 4, 3SG 12, 1PL 24, 2PL 24, 3PL 0 |

These are pre-review totals. All 3PL readings collide with other analyses
in the isolated nominal paradigm. More regular roots cannot resolve this.
Only four vowel-final families support 2SG and 3SG here. Preserve that
limitation in #3 and recheck independent family counts in every partition
in #6. If support is inadequate after review, expand the relevant strata
and rerun before freezing. No sample-size or performance claim follows.

## Evidence and handoff

1. Give each reviewer a separate copy of `review-template.jsonl`. Its
   opaque example IDs and ordering hide generated labels. Reconstruct
   segments, morphemes and all features independently before consulting the
   proposed answers. Use the [review rules](DATA_SPEC.md#independent-review-and-disagreements).
2. Check `inventory.jsonl` for provenance, `attempts.jsonl` for edits and
   retries, `exclusions.jsonl` for competing readings and `screening.jsonl`
   for exact lookup evidence. Reference the same manifest from both logs.
   Retain initial decisions separately and log any adjudication.
3. Only after both independent reviews compare with `candidates.jsonl`.
   Resolve discrepancies, remove rejected items symmetrically, rescreen edits
   and recount support. This command never promotes a record to accepted.
4. Keep all pilot families out of main testing, including rejected or
   superseded variants. Preserve every version's `exclude_from_main_test`
   list and attempt log for the #17 audit. No main-study data is loaded here.
