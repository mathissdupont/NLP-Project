"""Regression checks for failures that could invalidate the study.

Accepted labels/reviewer names in these fixtures are synthetic test metadata,
not claims that research examples have been reviewed.
"""

from array import array
from copy import deepcopy
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from turkish_morphology.config import load_config, require_pinned_models
from turkish_morphology.data.handoff import (
    apply_exclusions, check_layer, check_ordered_ids, check_prediction_group,
    label_inventory, pilot_handoff,
)
from turkish_morphology.data.validation import (
    load_jsonl, probe_training_records, validate_records,
)
from turkish_morphology.experiments import prepare_run, sha256


REPO = Path(__file__).resolve().parents[1]
SOURCE = {
    "sources": [{
        "source_id": "synthetic-fixture", "title": "Unit-test fixtures only",
        "location": "tests/test_research_integrity.py", "version": "test-v1",
        "license": "Synthetic internal test fixture", "redistribution": "test-only",
        "approved_for_research": True, "role": "Simulate approval in isolated tests",
    }]
}


def release_fixture() -> list[dict]:
    records = []
    for split, roots in (("train", ("ev", "döp")), ("dev", ("göl", "zöp")), ("test", ("taş", "nıp"))):
        for kind, root in zip(("real", "nonce"), roots):
            records.append({
                "schema_version": "0.1.0", "id": f"{split}-{kind}",
                "root_id": f"root-{split}-{kind}", "pair_id": f"pair-{split}",
                "root": root, "root_type": kind, "surface": root,
                "segments": [root], "morphemes": [],
                "features": {"Number": "Sing", "Case": "Nom", "Possession": "No", "Person[psor]": None, "Number[psor]": None},
                "split": split, "validation_status": "accepted",
                "screening_status": "passed" if kind == "nonce" else "not_applicable",
                "source_id": "synthetic-fixture", "reviewers": ["test-reviewer-a", "test-reviewer-b"],
                "notes": "Synthetic fixture; not an accepted research observation.",
            })
    return records


class DatasetIntegrityTests(unittest.TestCase):
    def test_examples_are_staging_only(self):
        records = load_jsonl(REPO / "data/examples/nominal.jsonl")
        sources = json.loads((REPO / "data/source_registry.json").read_text(encoding="utf-8"))
        self.assertTrue(validate_records(records, sources=sources).valid)
        release = validate_records(records, release=True, sources=sources)
        self.assertFalse(release.valid)
        self.assertTrue(any("accepted" in error for error in release.errors))
        self.assertTrue(any("screening" in error for error in release.errors))

    def test_complete_fixture_passes_selected_release_checks(self):
        report = validate_records(release_fixture(), release=True, sources=SOURCE)
        self.assertEqual(report.errors, [])
        self.assertEqual((report.records, report.roots, report.pairs), (6, 6, 3))

    def test_root_id_leakage_is_rejected(self):
        records = release_fixture()
        records[2]["root_id"] = records[0]["root_id"]
        report = validate_records(records)
        self.assertTrue(any("root_id leakage" in error for error in report.errors))

    def test_pair_leakage_is_rejected_even_when_roots_differ(self):
        records = release_fixture()
        records[2]["pair_id"] = records[0]["pair_id"]
        report = validate_records(records)
        self.assertTrue(any("pair_id leakage" in error for error in report.errors))

    def test_surface_overlap_is_rejected_even_under_different_ids(self):
        records = release_fixture()
        records[2].update(root="ev", surface="ev", segments=["ev"])
        report = validate_records(records)
        self.assertTrue(any("surface leakage" in error for error in report.errors))
        self.assertTrue(any("multiple root IDs" in error for error in report.errors))

    def test_nfc_equivalent_spellings_cannot_bypass_checks(self):
        records = release_fixture()
        records[2].update(root="go\u0308l", surface="go\u0308l", segments=["go\u0308l"])
        report = validate_records(records)
        self.assertTrue(any("Unicode NFC" in error for error in report.errors))

    def test_dotless_i_is_preserved_as_valid_turkish_text(self):
        records = release_fixture()
        records[0].update(root="ışık", surface="ışık", segments=["ışık"])
        self.assertTrue(validate_records(records).valid)

    def test_feature_morpheme_disagreement_is_rejected(self):
        records = release_fixture()
        records[0]["features"]["Number"] = "Plur"
        self.assertTrue(any("morphemes must match" in error for error in validate_records(records).errors))

    def test_possessor_number_is_not_noun_number(self):
        record = load_jsonl(REPO / "data/examples/nominal.jsonl")[0]
        record.update(surface="gölümüzden", segments=["göl", "ümüz", "den"], morphemes=["POSS_1PL", "ABL"])
        record["features"]["Number"] = "Sing"
        self.assertTrue(validate_records([record]).valid)
        record["features"]["Number[psor]"] = "Sing"
        self.assertFalse(validate_records([record]).valid)

    def test_unpossessed_form_cannot_carry_possessor_labels(self):
        records = release_fixture()
        records[0]["features"]["Person[psor]"] = "1"
        self.assertFalse(validate_records(records).valid)

    def test_release_requires_review_and_approved_sources(self):
        records = release_fixture()
        records[0]["reviewers"] = ["test-reviewer-a"]
        sources = deepcopy(SOURCE)
        sources["sources"][0]["approved_for_research"] = False
        report = validate_records(records, release=True, sources=sources)
        self.assertTrue(any("two distinct" in error for error in report.errors))
        self.assertTrue(any("not approved" in error for error in report.errors))

    def test_training_selector_excludes_nonce_audit_members(self):
        selected = probe_training_records(release_fixture())
        self.assertEqual([record["id"] for record in selected], ["train-real"])

    def test_training_selector_rejects_pending_real_forms(self):
        records = release_fixture()
        records[0]["validation_status"] = "pending"
        with self.assertRaisesRegex(ValueError, "unaccepted"):
            probe_training_records(records)

    def test_missing_pair_member_is_not_release_ready(self):
        report = validate_records(release_fixture()[:-1], release=True, sources=SOURCE)
        self.assertTrue(any("one real and one nonce" in error for error in report.errors))


class PilotHandoffTests(unittest.TestCase):
    def test_only_applicable_targets_use_the_same_ordered_subset(self):
        records = release_fixture()
        # Add a matched singular noun + plural possessor to each training side.
        for row, suffix in zip(deepcopy(records[:2]), ["imiz", "ümüz"]):
            row.update(id=row["id"] + "-poss", surface=row["root"] + suffix,
                       segments=[row["root"], suffix], morphemes=["POSS_1PL"])
            row["features"].update({"Possession": "Yes", "Person[psor]": "1",
                                    "Number[psor]": "Plur"})
            records.insert(0, row)
        self.assertTrue(validate_records(records, release=True, sources=SOURCE).valid)
        handoff = pilot_handoff(records, list(label_inventory()))
        self.assertEqual(handoff["cache_ids"], [
            "train-real-poss", "train-real", "dev-real", "dev-nonce", "test-real", "test-nonce"
        ])
        tasks = handoff["tasks"]
        self.assertEqual(tasks["Number"]["ids"]["fit"], ["train-real-poss", "train-real"])
        self.assertEqual(tasks["Number[psor]"]["ids"]["fit"], ["train-real-poss"])
        self.assertEqual(tasks["Person[psor]"]["labels"], ["1", "2", "3"])
        self.assertEqual(tasks["Person[psor]"]["ids"]["dev_nonce"], [])
        self.assertEqual(tasks["Case"]["labels"], ["Nom", "Acc", "Dat", "Loc", "Abl", "Gen"])
        for group in ("dev_real", "dev_nonce", "test_real", "test_nonce"):
            self.assertEqual(tasks["Case"]["ids"][group], [group.replace("_", "-")])

    def test_pair_comparison_checks_all_features_before_filtering(self):
        for index in (1, 3, 5):
            with self.subTest(split=index):
                records = release_fixture()
                row = records[index]
                suffix = "lar" if row["root"] == "nıp" else "ler"
                row.update(surface=row["root"] + suffix, segments=[row["root"], suffix],
                           morphemes=["PL"])
                row["features"]["Number"] = "Plur"
                self.assertTrue(validate_records(records, release=True, sources=SOURCE).valid)
                with self.assertRaisesRegex(ValueError, "unmatched real/nonce"):
                    pilot_handoff(records, ["Case"])

    def test_duplicate_bundle_cannot_reweight_a_pair(self):
        rows = release_fixture()
        with self.assertRaisesRegex(ValueError, "duplicate analysis"):
            pilot_handoff(rows + [rows[-1]], ["Number"])

    def test_staging_examples_cannot_become_a_pilot_handoff(self):
        rows = load_jsonl(REPO / "data/examples/nominal.jsonl")
        with self.assertRaisesRegex(ValueError, "accepted, partitioned"):
            pilot_handoff(rows, ["Number"])

    def test_alignment_failure_removes_only_the_matching_bundle_on_both_sides(self):
        records = release_fixture()
        for row in deepcopy(records[2:4]):
            row.update(id=row["id"] + "-plural", surface=row["root"] + "ler",
                       segments=[row["root"], "ler"], morphemes=["PL"])
            row["features"]["Number"] = "Plur"
            records.append(row)
        self.assertTrue(validate_records(records, release=True, sources=SOURCE).valid)
        original = pilot_handoff(records, ["Number"])
        before = deepcopy(original)
        result = apply_exclusions(original, records, {"dev-nonce": "truncation"})
        self.assertEqual(original, before)
        self.assertEqual(result["exclusions"], {
            "dev-nonce": "truncation", "dev-real": "paired alignment failure",
        })
        self.assertEqual(result["tasks"]["Number"]["ids"]["dev_real"], ["dev-real-plural"])
        self.assertEqual(result["tasks"]["Number"]["ids"]["dev_nonce"], ["dev-nonce-plural"])
        self.assertEqual(result["cache_ids"], [
            "train-real", "test-real", "test-nonce", "dev-real-plural", "dev-nonce-plural"
        ])
        with self.assertRaisesRegex(ValueError, "original handoff"):
            apply_exclusions(result, records, {"test-real": "another model"})
        for reasons in ({"train-nonce": "audit"}, {"other": "unknown"}, {"test-real": " "}):
            with self.subTest(reasons=reasons), self.assertRaises(ValueError):
                apply_exclusions(original, records, reasons)

    def test_layer_shape_dtype_finiteness_and_ids(self):
        handoff = pilot_handoff(release_fixture(), ["Case"])
        ids = handoff["cache_ids"]

        def matrix(code="f", first=0.0, shape=(5, 2)):
            data = array(code, [first] + [0.0] * 9)
            return memoryview(data).cast("B").cast(code, shape)

        check_layer(handoff, ids, matrix(), hidden_size=2)
        for bad in (matrix("d"), matrix(shape=(2, 5)), matrix(first=float("nan")),
                    matrix(first=float("inf"))):
            with self.subTest(dtype=bad.format, shape=bad.shape), self.assertRaises(ValueError):
                check_layer(handoff, ids, bad, hidden_size=2)
        with self.assertRaisesRegex(ValueError, "ID mismatch"):
            check_layer(handoff, ids[::-1], matrix(), hidden_size=2)

    def test_one_group_has_fixed_identity_and_gold_but_may_predict_wrongly(self):
        records = release_fixture()
        handoff = pilot_handoff(records, ["Case", "Person[psor]"])
        identity = dict(run_id="synthetic", model="encoder", layer=0, seed=13, feature="Case")
        row = dict(**identity, example_id="dev-real", pair_id="pair-dev", root_type="real",
                   condition="root_generalization", split="dev", gold="Nom", prediction="Acc")

        def check(rows):
            check_prediction_group(handoff, records, rows, group="dev_real", **identity)

        check([row])
        for key, invalid in (
            ("example_id", "dev-nonce"), ("pair_id", "pair-test"), ("gold", "Acc"),
            ("seed", 13.0), ("layer", False), ("model", "other"), ("run_id", "other"),
            ("feature", "Number"), ("root_type", "nonce"), ("split", "test"),
            ("condition", "composition_holdout"), ("prediction", "Sing"),
        ):
            with self.subTest(field=key), self.assertRaises(ValueError):
                check([{**row, key: invalid}])
        for rows in ([], [row, row], [{k: v for k, v in row.items() if k != "prediction"}]):
            with self.assertRaises(ValueError):
                check(rows)
        identity.update(feature="Person[psor]")
        check([])
        with self.assertRaises(ValueError):
            check([{**row, **identity}])

    def test_baseline_requires_an_explicit_null_layer(self):
        records = release_fixture()
        handoff = pilot_handoff(records, ["Number"])
        identity = dict(run_id="synthetic", model="majority", layer=None, seed=13, feature="Number")
        row = dict(**identity, example_id="test-nonce", pair_id="pair-test", root_type="nonce",
                   condition="root_generalization", split="test", gold="Sing", prediction="Sing")
        check_prediction_group(handoff, records, [row], group="test_nonce", **identity)
        for model, layer in (("majority", 0), ("char_ngram", 1), ("berturk", None)):
            plan = dict(identity, model=model, layer=layer)
            with self.assertRaisesRegex(ValueError, "layer"):
                check_prediction_group(handoff, records, [{**row, **plan}], group="test_nonce", **plan)
        del row["layer"]
        with self.assertRaisesRegex(ValueError, "layer"):
            check_prediction_group(handoff, records, [row], group="test_nonce", **identity)
        with self.assertRaisesRegex(ValueError, "dev or test"):
            check_prediction_group(handoff, records, [], group="fit", **identity)

    def test_alignment_rejects_permutations_duplicates_missing_extra_and_wrong_ids(self):
        expected = ["b", "a"]
        check_ordered_ids(expected, ["b", "a"])
        for bad in (["a", "b"], ["b", "b"], ["b"], ["b", "a", "c"], ["b", "c"]):
            with self.subTest(observed=bad), self.assertRaises(ValueError):
                check_ordered_ids(expected, bad)


class ConfigurationAndRunTests(unittest.TestCase):
    def test_missing_or_misspelled_stage_cannot_skip_pilot_checks(self):
        config = (REPO / "configs/pilot.toml").read_text(encoding="utf-8")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            for replacement in ("", 'stage = "piolt"'):
                path.write_text(config.replace('stage = "pilot"', replacement), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "stage"):
                    load_config(path)

    def test_pilot_config_has_pinned_revisions_for_all_models(self):
        config = load_config(REPO / "configs/pilot.toml")
        for model in config["models"]:
            model["enabled"] = True
        require_pinned_models(config)

    def test_unresolved_revision_is_rejected_for_each_model(self):
        for index in range(3):
            with self.subTest(model=index):
                config = load_config(REPO / "configs/pilot.toml")
                config["models"][index].update(enabled=True, revision="UNRESOLVED")
                with self.assertRaisesRegex(ValueError, "verified"):
                    require_pinned_models(config)

    def test_model_selection_on_test_data_is_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            text = (REPO / "configs/pilot.toml").read_text(encoding="utf-8")
            path.write_text(text.replace('selection_split = "dev"', 'selection_split = "test"'), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "dev partition"):
                load_config(path)

    def test_prepare_run_snapshots_inputs_without_fabricating_results(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            config_path, dataset_path, source_path = root / "config.toml", root / "dataset.jsonl", root / "sources.json"
            # Syntactically pinned fake revisions are for offline tests only.
            text = (REPO / "configs/pilot.toml").read_text(encoding="utf-8")
            config_path.write_text(re.sub(r'^revision = ".*"$', 'revision = "' + "a" * 40 + '"', text, flags=re.MULTILINE), encoding="utf-8")
            dataset_path.write_text("\n".join(json.dumps(record, ensure_ascii=False) for record in release_fixture()) + "\n", encoding="utf-8")
            source_path.write_text(json.dumps(SOURCE), encoding="utf-8")
            run_dir = prepare_run(config_path, dataset_path, source_path, root / "runs")
            manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["status"], "prepared")
            self.assertNotIn("metrics", manifest)
            entry = manifest["inputs"]["pilot_handoff"]
            handoff = json.loads((run_dir / entry["file"]).read_text(encoding="utf-8"))
            self.assertEqual(handoff["tasks"]["Case"]["ids"]["fit"], ["train-real"])
            self.assertNotIn("train-nonce", handoff["cache_ids"])
            self.assertEqual(manifest["dataset_summary"]["probe_training_records"], 1)
            for entry in manifest["inputs"].values():
                self.assertEqual(entry["sha256"], sha256(run_dir / entry["file"]))
            original_hash = manifest["inputs"]["dataset"]["sha256"]
            dataset_path.write_text("changed after preparation", encoding="utf-8")
            self.assertEqual(sha256(run_dir / "dataset.jsonl"), original_hash)

    def test_mismatched_bundles_cannot_produce_a_prepared_pilot(self):
        records = release_fixture()
        row = records[3]
        row.update(surface="zöpler", segments=["zöp", "ler"], morphemes=["PL"])
        row["features"]["Number"] = "Plur"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            dataset, sources = root / "data.jsonl", root / "sources.json"
            dataset.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
            sources.write_text(json.dumps(SOURCE), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unmatched real/nonce"):
                prepare_run(REPO / "configs/pilot.toml", dataset, sources, root / "runs")
            run_dir, = (root / "runs").iterdir()
            self.assertTrue((run_dir / "PREPARATION_FAILED.txt").is_file())
            self.assertFalse((run_dir / "manifest.json").exists())
            self.assertFalse((run_dir / "pilot_handoff.json").exists())

    def test_unpinned_preparation_fails_before_creating_a_run(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "runs"
            config_path = root / "config.toml"
            text = (REPO / "configs/pilot.toml").read_text(encoding="utf-8")
            config_path.write_text(re.sub(r'^revision = ".*"$', 'revision = "UNRESOLVED"', text, flags=re.MULTILINE), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "verified"):
                prepare_run(config_path, Path("missing.jsonl"), Path("missing-sources.json"), output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
