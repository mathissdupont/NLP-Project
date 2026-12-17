"""Tiny offline examples for the unassigned pilot audit."""

from copy import deepcopy
import unittest

from turkish_morphology.data.pilot_support import count_partitions


def examples():
    rows = []
    for index, (real, nonce) in enumerate([("masa", "baza"), ("kasa", "tasa"),
                                           ("yama", "sama"), ("dama", "lama")]):
        forms = [
            ([], [], "Nom", None, None),
            (["yı"], ["ACC"], "Acc", None, None),
            (["mız", "a"], ["POSS_1PL", "DAT"], "Dat", "1", "Plur"),
            (["n", "da"], ["POSS_2SG", "LOC"], "Loc", "2", "Sing"),
            (["lar", "dan"], ["PL", "ABL"], "Abl", None, None),
        ]
        if index != 3:
            forms.append((["sı", "nın"], ["POSS_3SG", "GEN"], "Gen", "3", "Sing"))
        for kind, root in (("real", real), ("nonce", nonce)):
            for parts, ids, case, person, number in forms:
                rows.append({
                    "schema_version": "0.1.0", "id": f"{index}-{kind}-{case}",
                    "pair_id": f"p{index}", "root_id": f"{index}-{kind}", "root": root,
                    "root_type": kind, "segments": [root, *parts], "morphemes": ids,
                    "surface": root + "".join(parts), "split": "unassigned",
                    "features": {"Number": "Plur" if "PL" in ids else "Sing", "Case": case,
                                 "Possession": "Yes" if person else "No",
                                 "Person[psor]": person, "Number[psor]": number},
                    "source_id": "test", "validation_status": "pending", "reviewers": [],
                    "screening_status": "pending" if kind == "nonce" else "not_applicable",
                    "notes": "Synthetic labels and root types for counting only.",
                })
    return rows


class PilotSupportTests(unittest.TestCase):
    def test_rejected_rows_never_contribute_support(self):
        for field in ("validation_status", "screening_status"):
            records = examples()
            next(r for r in records if r["root_type"] == "nonce")[field] = "rejected"
            with self.assertRaisesRegex(ValueError, "rejected"):
                count_partitions(records, 1, 1)

    def test_two_missing_labels_in_one_family_do_not_double_count_failures(self):
        records = examples()
        before = deepcopy(records)
        result = count_partitions(records, 1, 1)
        self.assertEqual(records, before)
        # Dev and test must be two of the three fully supported families.
        self.assertEqual(result["allocations"], 4 * 3)
        self.assertEqual(result["complete"], 3 * 2)
        self.assertEqual(result["incomplete"], 6)
        rare = [s for s in result["support"] if s["families"] < 4]
        self.assertEqual({s["label"] for s in rare}, {"3", "Gen"})
        for item in rare:
            self.assertEqual(item["missing_in"], {"train": 0, "dev": 3, "test": 3})

    def test_asymmetry_is_detected_before_counting(self):
        with self.assertRaisesRegex(ValueError, "unmatched"):
            count_partitions(examples()[:-1], 1, 1)

    def test_invalid_sizes_and_prior_split_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            count_partitions(examples(), 2, 2)
        records = examples()
        records[0]["split"] = "dev"
        with self.assertRaisesRegex(ValueError, "unassigned"):
            count_partitions(records, 1, 1)
