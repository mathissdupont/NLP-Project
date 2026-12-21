"""Offline prospective checks. No real candidate decisions or test predictions."""
from collections import Counter
from importlib.util import find_spec
from unittest import TestCase, skipUnless

from turkish_morphology.data.nominal import CASES
from turkish_morphology.publication.inventory import forms, panel
from turkish_morphology.publication.review import agreement, allocate, ballots


class PublicationTests(TestCase):
    def test_agreement_keeps_uncertainty(self):
        a = dict(x="accept", y="reject", z="unsure")
        b = dict(x="accept", y="unsure", z="unsure", extra="reject")
        result = agreement(dict(A=a, B=b))
        self.assertEqual(result["n"], 3)
        self.assertAlmostEqual(result["raw"], 2/3)
        self.assertAlmostEqual(result["kappa"], .5)
        self.assertIsNone(agreement(dict(A=b, B=dict(y="unsure")))["kappa"])

    def test_design(self):
        groups = panel()
        rows, _ = forms("elma", groups)
        self.assertEqual(len({r["surface"] for r in rows.values()}), 30)
        for arm in "AB":
            keys = [k for k in groups if groups[k] == arm]
            self.assertEqual(Counter(k[2] for k in keys), {c: 2 for c in CASES})
            self.assertEqual(Counter(k[0] for k in keys), {"Sing": 6, "Plur": 6})
            self.assertEqual(Counter(k[1] for k in keys), {"1SG": 4, "1PL": 4, "2PL": 4})
            self.assertEqual(Counter(len(rows[k]["morphemes"]) for k in keys), {1: 1, 2: 6, 3: 5})

    def test_allocation(self):
        pairs = {str(i): dict(stratum="x", count=i % 3) for i in range(280)}
        cfg = dict(seed=4821, design=dict(train=96, dev=24, test=120))
        result = allocate(pairs, cfg)
        self.assertEqual(result, allocate(dict(reversed(list(pairs.items()))), cfg))
        self.assertEqual({k:len(v) for k,v in result.items()}, cfg["design"])
        self.assertEqual(len(set().union(*result.values())), 240)
        with self.assertRaises(ValueError):
            allocate(dict(list(pairs.items())[:239]), cfg)

    def test_independent_votes(self):
        first = dict(reviewer="one", slot="A", decision="accept", reason="fixture",
                     utc="2026-01-01T00:00:00Z", checked=True, digest="key", pair_id="dummy")
        other = dict(first, reviewer="two", slot="B", decision="unsure")
        self.assertEqual(ballots([[first],[other]], "key", {"dummy"})["B"]["dummy"], "unsure")
        for change in (dict(digest="wrong"), dict(reviewer="one"), dict(reason=" "),
                       dict(slot="A"), dict(decision="accept", checked=False)):
            with self.assertRaises(ValueError):
                ballots([[first],[dict(other, **change)]], "key", {"dummy"})

    @skipUnless(find_spec("scipy"), "optional power analysis")
    def test_power(self):
        from turkish_morphology.publication.design import power
        self.assertAlmostEqual(power(120, 0, .30), .05)
        self.assertAlmostEqual(power(120, .08, .30), .82576794)
        self.assertLess(power(112, .08, .30), .80)
        self.assertGreaterEqual(power(113, .08, .30), .80)

    @skipUnless(find_spec("scipy"), "optional paired inference")
    def test_endpoint(self):
        from turkish_morphology.publication.endpoint import case_gap
        rows, guesses = [], {}
        for family in range(120):
            for kind in ("real", "nonce"):
                for j, case in enumerate(list(CASES)*5):
                    i = len(rows)
                    rows.append(dict(id=i, split="test", pair_id=family, root_type=kind,
                                     morphemes=[str(j)], features=dict(Case=case)))
                    guesses[i] = "Nom" if kind == "nonce" and family < 60 else case
        result = case_gap(rows, guesses, range(120))
        self.assertAlmostEqual(result["gap"], (1-1/21)/2)
        self.assertLess(result["p_two_sided"], .05)
        with self.assertRaises(ValueError):
            case_gap(rows[:-1], guesses, range(120))
        rows[-1]["morphemes"] = ["extra"]
        with self.assertRaises(ValueError):
            case_gap(rows, guesses, range(120))
