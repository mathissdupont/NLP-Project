# Independent review and pilot splits

The tools for #32 implement the workflow for #5 and #6. The real inventory still needs two independent Turkish-speaking reviewers and the agreed protocol in #3. Never use synthetic decisions as study observations.

## 1. Make two blank forms

Install the foundation package, obtain the [two pinned local sources](DATA_SPEC.md#offline-screening-and-evidence), and follow [the build instructions](PILOT_CANDIDATES.md). Run from the repository root. Replace the pilot path with the actual local folder when needed.

```sh
python -m turkish_morphology.data.pilot_release forms data/processed/pilot-v1-pending --output data/processed/inceleme
```

All commands replay the candidate generator against the pinned source bytes and check the six evidence file hashes. Each output path must be new. Keep the generated forms, reviewer identifiers, raw evidence, votes and split files outside Git.

## 2. Review independently

Open **review-A.html** and **review-B.html** separately, one per reviewer. Each file contains the isolated forms and blank fields. Work offline. Enter a stable personal reviewer code and reconstruct the segments, noun number, possessor and case independently. The page derives the morpheme codes from your selections. Check those codes. Give a reason for each decision.

For the first pass, record uncertain or provisional analyses with *Kararsız*. Preserve a JSONL export before checking sources. Use the pair and example IDs to consult the local inventory, attempts, exclusions and screening logs per [DATA_SPEC](DATA_SPEC.md#independent-review-and-disagreements). Only confirm the evidence checkbox after checking those materials. Keep each reviewer's initial analysis and final decision separate. Compare the generated key only after the independent pass.

**Kaydet ve ilerle** stores a row in this browser. File URL storage may be unavailable or cleared. Use **JSONL indir** frequently, including at the end. **JSONL yükle** restores a saved export to the same form. An empty form cannot be exported. The page does not transmit any data. Keep final exports as `review-A.jsonl` and `review-B.jsonl` in a local folder under data/processed.

## 3. Compare and resolve

```sh
python -m turkish_morphology.data.pilot_release compare data/processed/pilot-v1-pending data/processed/review-A.jsonl data/processed/review-B.jsonl --output data/processed/comparison.json
```

Check the counts, paired votes, identical votes and identical nonempty analyses. Divide agreement counts by paired votes only if that denominator is positive. A partial export can produce a diagnostic comparison. The report lists missing rows, conflicting decisions, uncertainty and analyses that differ from the key. Resolve them together and keep the initial logs, date, participants and rationale in a separate local record. Recheck corrections independently and export new logs. Changes to candidate data require a new build, rescreening and new reviews.

Two rejections exclude the corresponding feature bundle from both roots. The remaining rows require two matching acceptances with the exact segmentation, morphemes and features. Both form IDs and distinct reviewer codes are required. The tool cannot verify who entered a code or whether the evidence was actually read. The team must check identities, independence and the adjudication log.

## 4. Freeze only after human review and protocol agreement

Substitute the approved seed, pair counts and protocol decision reference for the uppercase placeholders. Record them before inspecting scores. Use a fresh output directory.

```sh
python -m turkish_morphology.data.pilot_release freeze data/processed/pilot-v1-pending data/processed/review-A.jsonl data/processed/review-B.jsonl --seed SEED --dev-pairs DEV --test-pairs TEST --protocol-ref DECISION --output data/splits/pilot-reviewed
python -m turkish_morphology validate-data data/splits/pilot-reviewed/dataset.jsonl --release
```

The procedure enumerates up to 100,000 whole-pair allocations. Every split needs all marginal labels. Every evaluated five-feature bundle must occur in real training. Among eligible allocations the lowest SHA-256 of compact sorted JSON containing the seed and assignment wins. This ordering depends on no model outputs. If no allocation works, review coverage and expand the inventory before repeating the process.

Inspect `split.json` for dataset identity, pair/root/example membership, actual fit IDs, allomorph counts, support per side, hashes and main-test exclusions. Nonce training rows count only as audit material. Preserve the original evidence and the review logs referenced by hash. Check `review.json` for losses and pending records. A release requires all three files, including `dataset.jsonl`. Rerun into a fresh directory with identical inputs and confirm the dataset digest. The version includes that digest.

Recheck support after alignment exclusions. A frozen split does not establish sample adequacy or resolve the zero 3PL possessor bundle. Preserve excluded families from all pilot versions for the later main-test overlap audit.
