"""Audit failure modes using synthetic data only."""

from unittest import TestCase

from paper.verified.check_private import (
    check_forms, check_holdout, check_partitions, check_separation,
)
from turkish_morphology.data.nominal import inflect


def sample(root, kind, number="Sing", owner=None, case="Nom"):
    return dict(inflect(root, number, owner, case), root_type=kind, root=root,
                pair_id="example", id=kind)


class PrivateAuditTests(TestCase):
    def test_duplicate_family_even_with_correct_counts(self):
        groups = {"train": ["a"], "test": ["b"], "excluded": ["c"]}
        sizes = dict.fromkeys(groups, 1)
        self.assertEqual(check_partitions(groups, sizes, "abc")["c"], "excluded")
        groups["test"] = ["a"]
        with self.assertRaisesRegex(ValueError, "family"):
            check_partitions(groups, sizes, "abc")

    def test_turkish_normalization(self):
        a = [{"root": "IŞIK", "surface": "IŞIKTA"}]
        b = [{"root": "ışık", "surface": "ışıklar"}]
        with self.assertRaisesRegex(ValueError, "root"):
            check_separation([a, b])
        b = [{"root": "başka", "surface": "ıs\u0327ıkta"}]
        with self.assertRaisesRegex(ValueError, "surface"):
            check_separation([a, b])

    def test_recompute_inflections_and_compare_suffixes(self):
        a = sample("ev", "real", case="Loc")
        b = sample("zev", "nonce", case="Loc")
        check_forms([a, b])
        with self.assertRaisesRegex(ValueError, "Inflection"):
            check_forms([a, dict(b, surface="zevda")])
        with self.assertRaisesRegex(ValueError, "suffixes"):
            check_forms([a, sample("zav", "nonce", case="Loc")])

    def test_novel_bundle_requires_observed_constituents(self):
        plural = sample("ev", "real", number="Plur")
        loc = sample("ev", "real", case="Loc")
        held = sample("toy", "nonce", number="Plur", case="Loc")
        check_holdout([plural, loc], [held])
        with self.assertRaisesRegex(ValueError, "overlap"):
            check_holdout([plural, loc, held], [held])
        with self.assertRaisesRegex(ValueError, "feature"):
            check_holdout([plural], [held])
        with self.assertRaisesRegex(ValueError, "morpheme"):
            check_holdout([plural, loc], [dict(held, morphemes=["PL", "UNKNOWN"])])
