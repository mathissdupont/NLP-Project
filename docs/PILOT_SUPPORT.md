# Pilot feasibility before split assignment (#6)

This read-only check counts possible pair allocations on an unassigned
pilot inventory. It checks the schema and paired bundles. Approval,
screening and release checks are separate. The script neither chooses a
split nor reads any model outputs.

```sh
python -m turkish_morphology.data.pilot_support data/processed/pilot-v1/candidates.jsonl --dev-pairs 2 --test-pairs 2
```

Each allocation puts whole pairs into disjoint train, dev and test sets.
The two evaluation sets have distinct roles. Within-partition order does
not count. A label is supported if at least one family has an applicable
example. Real and nonce sides match on full bundles, so the audit counts
only real examples. This avoids counting nonce training records as support.
Null possessor values are inapplicable. Class labels come from the schema.
The exhaustive check is limited to 100,000 allocations for small pilots.

## Local pre-review check on 2026-12-14

Candidate SHA-256 `77e39a5fecf408fa191430aea65ce635747ee1340c8d635cbe723f21ae9b459a`.
For 12 pairs, 8/2/2 approximates the proposed 70/15/15 fractions.
The input was pending review. No split, seed or dataset was frozen.

- The 328 rows match on all five features across 164 paired bundles.
- Every marginal label occurs in all 12 families except third-person
  possession, which occurs in four. Each of those families is vowel-final.
- Of 2,970 allocations, 864 put every applicable label in all partitions.
  Third person is absent from train in 6 allocations, from dev in 1,260 and
  from test in 1,260. The latter two counts overlap in 420 allocations.
- Independent count: dev and test can each contain one supporting family
  in 4 × 8 × 3 × 7 = 672 ways. One side can have two and the other one
  in 2 × 6 × 2 × 8 = 192 more ways. Two on each side would exhaust the
  four and leave none in train.

The proposed pilot rule is to require coverage before seed-based sampling
and record all constraints. This is a minimal check. The combined
third-person plural possessor bundle has no unambiguous example, even
though both marginal labels occur. Sparse family counts and the association
between third person and stem ending limit interpretation. Recount after
human exclusions and model alignment failures. Do not select splits using
prediction scores. Wait for the #3 protocol and #5 accepted inventory
before producing a release manifest and auditing actual splits and allomorphs.
