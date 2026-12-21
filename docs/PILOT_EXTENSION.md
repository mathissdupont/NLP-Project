# Review-guided pilot expansion

This local extension explores more inflections and more root families. Every new row starts pending, with an empty reviewer list and no partition. Do not treat the generated labels as human judgments. The original pilot and all three exports remain unchanged.

## Reproduce

Use the foundation environment and the two pinned local sources from [DATA_SPEC](DATA_SPEC.md). From the repository root, point the command at the original pilot and three complete, independent exports. Use a new output directory each time.

```sh
python -m turkish_morphology.data.augment data/processed/pilot-v1-pending data/processed/pilot-reviews-20261220/review-A.jsonl data/processed/pilot-reviews-20261220/review-B.jsonl data/processed/pilot-reviews-20261220/review-C.jsonl --output data/processed/pilot-extension-v1
python -m turkish_morphology validate-data data/processed/pilot-extension-v1/candidates.jsonl
```

## Selection and interpretation

1. Replay the original pilot. Verify the source and candidate hashes. Compare all three logs against the original IDs and reference analyses. Only feature bundles with unanimous matching acceptance of both the real and nonce members can supply templates.
2. For an existing pair with at least one such template, enumerate the regular nominal paradigm on both sides. Remove ambiguous readings before selecting new forms. Skip every original ID, even when the original vote is unresolved. The supporting IDs establish eligibility of the family only. The unseen inflections come from the morphology rules.
3. The additional UD Turkish GB coordinates in `configs/pilot_extension.json` supply two further noun candidates per final-vowel and ending stratum. Create screened nonce counterparts with seed 44, preserving original pair IDs and reserving previously attempted roots. Transfer only agreed bundles from the same stratum. Reserve the resulting pilot families for the pilot, excluding them from main-test selection.
4. Recheck exact matches against UD Turkish GB and Zemberek and validate IDs, segmentation, duplicates and real/nonce pairing. Zero hits do not establish lexical novelty. Check stem alternation, derivation, names and plausibility independently before use. The expanded pairs are candidate families, not independent evidence about model performance. The three existing logs apply only to the original inventory.

## Local files

- `candidates.jsonl` contains new candidate records only. `held.jsonl` contains inflections held back when the original bare noun on either side lacked consensus. Both files require human validation before release.
- `combined.jsonl` is an audit inventory including original, new and held records. Keep it out of training and scoring. No original row has been adjudicated or promoted.
- `unresolved.jsonl` retains differences for joint review. Record the outcome, participants, date and reasons separately. Keep this file and all raw votes private.
- `lineage.jsonl` links generated IDs to supporting records. `withheld.jsonl` lists proposed transfers without support. `exclusions.jsonl` records morphology exclusions. The manifest records hashes, counts and family exclusions.
- `review-template.jsonl` contains blank entries for the new candidates. The original form digest remains specific to its original rows. No votes are copied into the template.

Source attribution and local use restrictions follow [the pilot sources](DATA_SPEC.md#source-scope-for-the-pilot). UD Turkish GB is by Çağrı Çöltekin with grammar examples from Göksel and Kerslake (2005), CC BY-SA 4.0. The extension selects noun coordinates and supplies new project-generated inflections and labels. Zemberek is used for local lookups only.
