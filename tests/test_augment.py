"""Synthetic inputs only. No reviewer exports or live corpora required."""

from copy import deepcopy
from unittest import TestCase

from turkish_morphology.data.augment import derive, separate_disputed_roots
from turkish_morphology.data.pilot import generate
from turkish_morphology.data.validation import load_jsonl, validate_records


class AugmentTests(TestCase):
    def setUp(self):
        from test_pilot import PilotTests
        fixture = PilotTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.run_build("pending")
        folder = fixture.base / "pending"
        self.old = load_jsonl(folder / "candidates.jsonl")
        self.inventory = load_jsonl(folder / "inventory.jsonl")
        self.report = {"outcomes": {row["id"]: "accept" for row in self.old}}

    def test_partial_agreement_does_not_transfer_and_bare_root_holds_family(self):
        pair = self.old[0]["pair_id"]
        bare = [r for r in self.old if r["pair_id"] == pair and not r["morphemes"]]
        self.assertEqual(len(bare), 2)
        self.report["outcomes"][bare[0]["id"]] = "disagreement"
        fresh = [dict(r, pair_id="extra", id="extra-" + r["id"])
                 for r in self.old if r["pair_id"] == pair]
        inventory = [dict(self.inventory[0], pair_id="extra")]
        extra = [dict(r, id="new-" + r["id"]) for r in bare]
        generated, lineage, withheld = derive(
            self.old, self.report, self.inventory, self.old + extra, fresh, inventory)
        self.assertEqual(len(withheld), 2)
        self.assertFalse(any(set(t["supporting_ids"]) & {r["id"] for r in bare} for t in lineage))
        ready, held = separate_disputed_roots(self.old, self.report, generated)
        self.assertEqual({r["pair_id"] for r in held}, {pair})
        self.assertEqual(len(ready), len(fresh) - 2)
        self.assertTrue(all(r["pair_id"] == "extra" and r["morphemes"] for r in ready))

    def test_full_paradigm_is_additive_and_pending(self):
        original = deepcopy(self.old)
        config = {"version": "test", "seed": 13,
                  "tokens": [(p["sentence_id"], p["token_id"]) for p in self.inventory]}
        _, _, full, excluded = generate(config, [p["lemma"] for p in self.inventory], {}, panel=None)
        self.assertEqual({e["reason"] for e in excluded}, {"ambiguous"})
        rows, lineage, withheld = derive(self.old, self.report, self.inventory, full, [], [])
        self.assertTrue(rows)
        self.assertEqual(self.old, original)
        self.assertEqual(len(rows), len(full) - len(original))
        self.assertEqual(len(rows), len(lineage))
        self.assertFalse(withheld)
        self.assertTrue(validate_records(original + rows).valid)
        self.assertFalse(validate_records(rows, release=True).valid)
        for row in rows:
            self.assertEqual(row["validation_status"], "pending")
            self.assertEqual(row["split"], "unassigned")
            self.assertFalse(row["reviewers"])
            self.assertNotEqual(row["screening_status"], "passed")
