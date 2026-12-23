"""Synthetic checks only. CI never needs the private D015 trials or UD files."""
from collections import Counter
from importlib.util import find_spec
from pathlib import Path
import sys
from unittest import TestCase, skipUnless


@skipUnless(find_spec("sklearn") and find_spec("scipy"), "optional ML stack")
class HoldoutTests(TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"paper/verified"))
        try:
            import analysis16
            cls.mod = analysis16
        finally:
            sys.path.pop(0)

    @staticmethod
    def sample(cases):
        return [dict(sentence=i//6, word_id=i%6+1, features=dict(Case=case), surface="ab")
                for i, case in enumerate(cases)]

    def test_balance_is_order_independent(self):
        rows = self.sample(["Nom"]*4 + ["Dat"]*2 + ["Acc"]*2 + ["Nom"])
        rows[-1]["surface"] = "cd"
        chosen, n, ceiling = self.mod.balanced(rows)
        self.assertEqual(n, 1)
        self.assertAlmostEqual(ceiling, 1/3)
        self.assertEqual(Counter(rows[i]["features"]["Case"] for i in chosen),
                         {"Nom":2, "Dat":2, "Acc":2})
        reverse = rows[::-1]
        ids, _, _ = self.mod.balanced(reverse)
        self.assertEqual(set(chosen), {len(rows)-1-i for i in ids})
        with self.assertRaises(ValueError):
            self.mod.balanced(rows[:4])

    def test_paired_sentences(self):
        gold = list(self.mod.CASES) * 2
        rows = self.sample(gold)
        wrong = gold[1:]+gold[:1]
        res = self.mod.sentence_gap(rows, gold, wrong, draws=33)
        self.assertEqual(res["sentences"], 2)
        self.assertEqual(res["estimate"], 1)
        self.assertEqual(res["percentiles"], [1., 1.])
        self.assertEqual(self.mod.sentence_gap(rows, wrong, wrong, 33)["estimate"], 0)
        with self.assertRaises(ValueError):
            self.mod.sentence_gap(rows, gold, wrong[:-1], draws=1)

    def test_missing_gold_draws_are_excluded(self):
        gold = list(self.mod.CASES)
        rows = self.sample(gold)
        rows[-1]["sentence"] = 1
        res = self.mod.sentence_gap(rows, gold, gold, 100)
        self.assertGreater(res["missing"], 0)
        self.assertEqual(res["missing"] + res["valid"], 100)
        self.assertEqual(res["percentiles"], [0., 0.])
        with self.assertRaises(ValueError):
            self.mod.digest(rows + rows[:1])
