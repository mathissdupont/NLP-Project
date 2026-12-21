# Independent review and pilot splits

The tools for #32 implement the workflow for #5 and #6. The real inventory needs at least two independent Turkish-speaking reviewers and the agreed protocol in #3. Never use synthetic decisions as study observations.

## 1. Make two or three blank forms

Install the foundation package, obtain the [two pinned local sources](DATA_SPEC.md#offline-screening-and-evidence), and follow [the build instructions](PILOT_CANDIDATES.md). Run from the repository root. Replace the pilot path with the actual local folder when needed.

```sh
python -m turkish_morphology.data.pilot_release forms data/processed/pilot-v1-pending --output data/processed/inceleme
```

All commands replay the candidate generator against the pinned source bytes and check the six evidence file hashes. Each output path must be new. Keep the generated forms, reviewer identifiers, raw evidence, votes and split files outside Git.

For the three-person pilot, add `--reviewers 3` to the forms command. This generates A, B and C for the same inventory. Existing A and B answers remain valid. Use a different short, stable identifier for each person, such as a lowercase first name. Each reviewer works independently through the entire list. Give C to the third reviewer and include `data/processed/review-C.jsonl` immediately after `review-B.jsonl` in **both** commands below. Without that third file only the supplied votes are considered.

## 2. Review independently

Open **review-A.html** and **review-B.html** separately, one per reviewer. Each file contains the isolated forms and blank fields. Work offline. Enter a stable personal reviewer code and reconstruct the segments, noun number, possessor and case independently. The page derives the morpheme codes from your selections. Check those codes. Give a reason for each decision.

**Hızlı mod** lets you click between letters to add or remove boundaries. Use **Eksiz** (B) for an uninflected word. Pick the features directly with the buttons or use 1–2 for noun number, Q–U along the top letter row for possession and A–H along the middle row for case. X saves a draft. These single-key shortcuts are inactive in text fields. You can still edit the segments by hand or switch off quick mode to use the dropdowns without losing your selections.

For the first pass, enter the segments and the three grammatical selections. Leave the decision and reason blank and use **Taslak kaydet** (Alt+T) for a provisional analysis. This saves a pending *Kararsız* entry with a reason indicating that evidence review is pending. For an ambiguous analysis choose *Kararsız* and give your own reason. The live checks compare spelling and segment count with your selections. They never supply the answer key.

Use **İlk turu indir** to preserve the first recorded analysis for each item before consulting sources. Older entries and imported entries start with the earliest version available in this browser. Keep any older initial exports separately. The form stores the first analysis separately when you first save or open evidence for an item. A provisional acceptance without evidence is saved in this first snapshot as pending.

For the second pass, use **Kanıt bekleyen** or **2. tur · Kanıtı aç** (Alt+G). The offline form embeds the verified source token, root pair, generation attempts, excluded forms and exact-match counts for the pair. The expandable table covers all the nonce forms. Zero means no exact hit in those two resources. Inspect the materials per [DATA_SPEC](DATA_SPEC.md#independent-review-and-disagreements) before checking the box yourself. The panel is hidden initially for independent review, but anyone with the file can inspect its contents. Keep the files private.

Use Alt+1, Alt+2 or Alt+3 for *Kabul*, *Ret* or *Kararsız*. Pick a matching editable reason with Alt+Q, Alt+W or Alt+E, or write your own. Save with Ctrl+Enter. The form offers a pause and backup every 25 distinct saved items. Reloading resumes at the first missing record, then the first unchecked record.

**Kaydet ve ilerle** stores a row in this browser. File URL storage may be unavailable or cleared. Use **JSONL indir** frequently, including at the end. **JSONL yükle** merges a saved export into the same form and asks before replacing conflicting rows. An empty form cannot be exported. The page does not transmit any data. Keep final exports as `review-A.jsonl` and `review-B.jsonl` in a local folder under data/processed.

## 3. Compare and resolve

```sh
python -m turkish_morphology.data.pilot_release compare data/processed/pilot-v1-pending data/processed/review-A.jsonl data/processed/review-B.jsonl --output data/processed/comparison.json
```

Check the counts, paired votes, identical votes and identical nonempty analyses. Divide agreement counts by paired votes only if that denominator is positive. A partial export can produce a diagnostic comparison. The report lists missing rows, conflicting decisions, uncertainty and analyses that differ from the key. Resolve them together and keep the initial logs, date, participants and rationale in a separate local record. Recheck corrections independently and export new logs. Changes to candidate data require a new build, rescreening and new reviews.

Unanimous rejection excludes the corresponding feature bundle from both roots. Retained rows require matching acceptances and analyses from every supplied reviewer. The `paired_votes` count covers records present in all supplied logs. A split vote, a missing row or an uncertain decision remains pending. Form IDs and reviewer codes must be distinct. The tool cannot verify who entered a code or whether the evidence was actually read. The team must check identities, independence and the adjudication log.

## 4. Freeze only after human review and protocol agreement

Substitute the approved seed, pair counts and protocol decision reference for the uppercase placeholders. Record them before inspecting scores. Use a fresh output directory.

```sh
python -m turkish_morphology.data.pilot_release freeze data/processed/pilot-v1-pending data/processed/review-A.jsonl data/processed/review-B.jsonl --seed SEED --dev-pairs DEV --test-pairs TEST --protocol-ref DECISION --output data/splits/pilot-reviewed
python -m turkish_morphology validate-data data/splits/pilot-reviewed/dataset.jsonl --release
```

The procedure enumerates up to 100,000 whole-pair allocations. Every split needs all marginal labels. Every evaluated five-feature bundle must occur in real training. Among eligible allocations the lowest SHA-256 of compact sorted JSON containing the seed and assignment wins. This ordering depends on no model outputs. If no allocation works, review coverage and expand the inventory before repeating the process.

Inspect `split.json` for dataset identity, pair/root/example membership, actual fit IDs, allomorph counts, support per side, hashes and main-test exclusions. Nonce training rows count only as audit material. Preserve the original evidence and the review logs referenced by hash. Check `review.json` for losses and pending records. A release requires all three files, including `dataset.jsonl`. Rerun into a fresh directory with identical inputs and confirm the dataset digest. The version includes that digest.

Recheck support after alignment exclusions. A frozen split does not establish sample adequacy or resolve the zero 3PL possessor bundle. Preserve excluded families from all pilot versions for the later main-test overlap audit.

## 5. Optional exploratory run before adjudication

For [D012](DECISIONS.md), use three complete independent exports from the
original pilot. Set the paths to those private files. The following writes
a separate exploratory subset. The full comparison stays in review.json,
and split.json lists each omitted ID with its reason. Check those files
before preparing any model inputs. Preserve all attempted pilot families,
including the [extension](PILOT_EXTENSION.md), for the main-test overlap audit.

```sh
python -m turkish_morphology.data.pilot_release explore data/processed/pilot-v1-pending review-A.jsonl review-B.jsonl review-C.jsonl --seed 42 --dev-pairs 2 --test-pairs 2 --protocol-ref D012 --output data/splits/exploratory-d012
```
