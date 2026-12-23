"""Synthetic audit fixtures, no new real decisions."""
from collections import Counter
from types import SimpleNamespace
from unittest import TestCase

from turkish_morphology.publication.quick import (
    MODE, alternatives, distribution, evaluate, key, sample_cards,
)


def fixture():
    groups = {str(i): [dict(id=str(i), nonce_id="x"+str(i), flags={"case":1} if i<3 else {})]
              for i in range(12)}
    selected = sample_cards(groups, 3)
    plan = dict(mode=MODE, sample=3, total_pairs=12, total_forms=720,
                cards={p:dict(rows=rows) for p,rows in selected.items()},
                assigned=distribution(selected))
    logs = [[dict(mode=MODE, digest=key(plan), reviewer=s, slot=s, rows=[[p, "x"+p]],
                  pair_id=p, decision="accept", checked=True, reason="fixture", utc="2026-01-01T00:00:00Z")
             for p in ids] for s,ids in plan["assigned"].items()]
    return plan, logs


class QuickCheck(TestCase):
    def test_all_flagged_rows_two_reviewers(self):
        plan, logs = fixture()
        self.assertTrue({"0","1","2"} <= plan["cards"].keys())
        self.assertEqual(Counter(p for ids in plan["assigned"].values() for p in ids),
                         Counter({p:2 for p in plan["cards"]}))
        result = evaluate(plan,logs)
        self.assertEqual(result["automatic_only_pairs"],6)
        self.assertEqual(result["automatic_only_forms"],708)
        self.assertFalse(result["sample_alert"])
        self.assertFalse(result["released"])
        self.assertIsNone(result["proposed_split"])

    def test_coverage_and_provenance(self):
        for changes in (dict(mode="full"), dict(digest="full"), dict(rows=[]),
                        dict(slot="other"), dict(checked=False)):
            plan, logs = fixture()
            logs[0][0].update(changes)
            with self.assertRaises(ValueError):
                evaluate(plan,logs)

    def test_unanswered_and_disputed_controls(self):
        plan, logs = fixture()
        row = next(r for r in logs[0] if int(r["pair_id"])>=3)
        row["decision"] = "unsure"
        result = evaluate(plan, logs)
        self.assertTrue(result["sample_alert"])
        self.assertIn(row["pair_id"],result["follow_up"])
        logs[0].remove(row)
        self.assertIn(row["pair_id"],evaluate(plan,logs)["missing_by_reviewer"][row["slot"]])

    def test_distinct_cases_only(self):
        def reading(*tags):
            return SimpleNamespace(dict_item=SimpleNamespace(lemma="x"),
                                   morphemes=[(SimpleNamespace(id_=t),"") for t in tags])
        self.assertEqual(alternatives([reading("Noun","A3sg","Dat"),
                                       reading("Noun","A3sg","Zero","Verb","Pres")], "Dat"), [])
        self.assertEqual(alternatives([reading("Noun","A3sg")],"Dat"), [("x","Yalın")])
