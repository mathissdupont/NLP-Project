"""Regular Turkish nouns and the published D015 design. No private inputs."""

from collections import Counter
import json
from pathlib import Path
from unittest import TestCase

from turkish_morphology.data.nominal import CASES, VOWELS, inflect
from turkish_morphology.data.pilot import candidate
from turkish_morphology.publication.inventory import forms, panel


class CaseDesignTests(TestCase):
    def test_case_labels_and_surface_forms(self):
        self.assertEqual(CASES, ("Nom", "Acc", "Dat", "Loc", "Abl", "Gen"))
        for root, number, owner, expected in [
            ("kutu", "Sing", None, "kutu kutuyu kutuya kutuda kutudan kutunun"),
            ("iş", "Sing", None, "iş işi işe işte işten işin"),
            ("göz", "Sing", None, "göz gözü göze gözde gözden gözün"),
            ("dal", "Sing", None, "dal dalı dala dalda daldan dalın"),
            ("ev", "Sing", "3SG", "evi evini evine evinde evinden evinin"),
            ("göl", "Plur", "1PL", "göllerimiz göllerimizi göllerimize "
             "göllerimizde göllerimizden göllerimizin"),
        ]:
            for case, surface in zip(CASES, expected.split(), strict=True):
                with self.subTest(root=root, case=case):
                    row = inflect(root, number, owner, case)
                    self.assertEqual(row["features"]["Case"], case)
                    self.assertEqual(row["surface"], surface)
                    self.assertEqual("".join(row["segments"]), surface)
                    self.assertNotIn("NOM", row["morphemes"])

    def test_nonce_substitution_preserves_suffixes(self):
        for root in ("kutu", "güneş", "okul", "sınıf", "göl", "orman", "kalem", "üzüm"):
            nonce = candidate(root, 4821, 1)
            with self.subTest(root=root):
                changed = {i for i, (a, b) in enumerate(zip(root, nonce, strict=True)) if a != b}
                self.assertEqual(changed, {i for i in range(len(root) - 1)
                                           if root[i] not in VOWELS and root[i+1] in VOWELS})
                self.assertTrue(all(nonce[i] not in VOWELS for i in changed))
                real, _ = forms(root, panel())
                fake, _ = forms(nonce, panel())
                for key in real:
                    self.assertEqual(real[key]["segments"][1:], fake[key]["segments"][1:])
                    self.assertEqual(real[key]["features"], fake[key]["features"])

    def test_crossed_panels_retain_constituents(self):
        groups = panel()
        self.assertEqual(Counter(k[2] for k in groups), dict.fromkeys(CASES, 5))
        self.assertEqual(Counter(k[1] for k in groups), {None: 4, "1SG": 9, "1PL": 9, "2PL": 8})
        self.assertFalse(any(p is None and c in ("Acc", "Gen") for _, p, c in groups))
        rows, _ = forms("kutu", groups)
        bundles = {k: tuple(r["morphemes"]) for k, r in rows.items()}
        self.assertEqual(len(set(bundles.values())), 30)
        for held in ("A", "B"):
            train = {k for k in groups if groups[k] != held}
            test = set(groups) - train
            self.assertEqual((len(train), len(test)), (18, 12))
            self.assertEqual(Counter(k[2] for k in train), dict.fromkeys(CASES, 3))
            for field in range(3):
                self.assertLessEqual({k[field] for k in test}, {k[field] for k in train})
            self.assertLessEqual({m for k in test for m in bundles[k]},
                                 {m for k in train for m in bundles[k]})

    def test_archived_selection_and_support(self):
        reports = Path(__file__).resolve().parents[1] / "reports" / "D015"

        def load(name):
            return json.loads((reports / name).read_text(encoding="utf8"))

        pool = load("inventory-summary.json")["manifest"]
        audit = load("short-audit.json")
        run = load("exploratory.json")
        review = run["review"]
        self.assertFalse(run["release"])
        self.assertEqual(review["plan"], audit["digest"])
        self.assertEqual(review["decisions"], 2 * audit["selected_pairs"])
        self.assertEqual(review["reviewed_forms"], 2 * audit["selected_rows"])
        self.assertEqual(review["reviewed_forms"] + review["automatic_only"], pool["rows"])
        self.assertEqual(sum(review["rejection_reasons"].values()), run["n_excluded"])
        self.assertEqual(review["totals"]["unresolved"], run["n_excluded"])
        selected = sum(run["roles"].values())
        self.assertEqual(pool["pairs"], selected + run["n_excluded"] + run["n_reserve"])
        self.assertEqual(selected * 2 * len(panel()), 14400)
        self.assertEqual((run["selected_audited_pairs"], run["selected_audited_forms"]), (65, 184))
        for model, result in run["metrics"].items():
            for side in ("real", "nonce"):
                with self.subTest(model=model, side=side):
                    if model != "char10":  # C=10 is a crossed-panel control only.
                        metric = result["primary"][side]
                        self.assertEqual(metric["n"], run["roles"]["test"] * len(panel()))
                        self.assertEqual(metric["support"], dict.fromkeys(CASES, 600))
                    if "cross" in result:
                        for arm in ("seen", "held"):
                            metric = result["cross"][arm][side]
                            self.assertEqual(metric["n"], run["roles"]["test"] * 24)
                            self.assertEqual(metric["support"], dict.fromkeys(CASES, 480))
