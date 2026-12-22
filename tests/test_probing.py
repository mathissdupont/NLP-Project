"""Synthetic acceptance metadata, embeddings and scores exercise the code only."""

from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from turkish_morphology.cli import main
from turkish_morphology.evaluation.metrics import classification_scores, score_group
from turkish_morphology.experiments import prepare_run, sha256
from turkish_morphology.data.handoff import pilot_handoff
from test_research_integrity import REPO, SOURCE, release_fixture
from test_pilot_support import examples


class MetricTests(unittest.TestCase):
    def test_matrix_picks_lowest_tied_dev_layer_and_rejects_missing_scores(self):
        from turkish_morphology.matrix import CHECKPOINTS, summary
        from turkish_morphology.data.handoff import BASELINES

        rows = []
        for model in (*BASELINES, *CHECKPOINTS):
            for layer in ([None] if model in BASELINES else range(13)):
                for seed in [13, 21]:
                    dev = .9 if layer in (1, 2) else .6
                    scores = {"dev_real": dev, "dev_nonce": 1, "test_real": 1 if layer == 2 else .5,
                              "test_nonce": .25}
                    rows.append(dict(feature="Case", seed=seed, model=model, layer=layer,
                                     groups={g: dict(n=3, macro_f1=v) for g, v in scores.items()}))
        selected = summary(rows[::-1], ["Case"], [13, 21])
        self.assertEqual([r["layer"] for r in selected], [None, None, 1, 1, 1])
        self.assertEqual({r["gap"] for r in selected}, {.25})
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            summary(rows[:-1], ["Case"], [13, 21])
        rows[0]["groups"]["test_real"]["macro_f1"] = None
        with self.assertRaisesRegex(ValueError, "support"):
            summary(rows, ["Case"], [13, 21])

    def test_fixed_inventory_and_hand_computed_scores(self):
        scores = classification_scores(["a", "b"], ["a", "b", "a"], ["a", "a", "a"])
        self.assertEqual(scores["confusion_matrix"], [[2, 0], [1, 0]])
        self.assertEqual(scores["per_class_f1"], {"a": 0.8, "b": 0})
        self.assertEqual(scores["accuracy"], 2 / 3)
        self.assertEqual(scores["macro_f1"], 0.4)
        missing = classification_scores(["a", "b"], ["b"], ["a"])
        self.assertEqual(missing["support"], {"a": 0, "b": 1})
        self.assertIsNone(missing["macro_f1"])
        self.assertIsNone(missing["per_class_f1"]["a"])
        for y in ([], ["unknown"]):
            with self.assertRaises(ValueError):
                classification_scores(["a"], ["a"], y)

    def test_only_empty_inapplicable_groups_allow_no_predictions(self):
        records = release_fixture()
        handoff = pilot_handoff(records, ["Case", "Person[psor]"])
        plan = dict(model="majority", layer=None, group="test_real", run_id="s", seed=13)
        empty = score_group(handoff, records, [], feature="Person[psor]", **plan)
        self.assertIsNone(empty["accuracy"])
        self.assertEqual(empty["n"], 0)
        with self.assertRaisesRegex(ValueError, "example IDs"):
            score_group(handoff, records, [], feature="Case", **plan)


@unittest.skipUnless(find_spec("sklearn") and find_spec("numpy"), "install .[probe]")
class ProbeTests(unittest.TestCase):
    def test_matrix_uses_common_pairs_even_if_only_one_encoder_fails(self):
        import numpy as np
        from turkish_morphology.matrix import CHECKPOINTS, common_inputs
        from turkish_morphology.probing.inputs import load_run

        _, _, records, original = load_run(self.prepare())
        bad = original["tasks"]["Case"]["ids"]["test_nonce"][0]
        ids = [r["id"] for r in records]
        caches = {}
        for index, name in enumerate(CHECKPOINTS):
            missing = [{"id": bad, "reason": "unknown"}] if name == "mbert" else []
            kept = [i for i in ids if i != bad or not missing]
            vectors = np.zeros((len(kept), 13, 768), dtype=np.float32)
            vectors[:, :, 0] = np.array([ids.index(i) for i in kept])[:, None] + 1000 * index
            caches[name] = vectors, {"excluded": missing}, {"ids": kept}
        retained, layers = common_inputs(records, original, caches)
        self.assertEqual(len(retained["exclusions"]), 2)
        self.assertNotIn(bad, retained["cache_ids"])
        self.assertEqual(len(layers), 39)
        for index, name in enumerate(CHECKPOINTS):
            self.assertEqual(layers[name, 12][:, 0].tolist(),
                             [ids.index(i) + 1000 * index for i in retained["cache_ids"]])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def prepare(self):
        config = (REPO / "configs/pilot.toml").read_text(encoding="utf-8")
        config = config.replace("[13, 21, 42, 87, 101]", "[13]")
        config = config.replace("[0.01, 0.1, 1.0, 10.0, 100.0]", "[1.0]")
        (self.root / "pilot.toml").write_text(config, encoding="utf-8")
        (self.root / "source.json").write_text(json.dumps(SOURCE), encoding="utf-8")
        records = examples()
        for row in records:
            row.update(split={"p0": "train", "p1": "dev", "p2": "test", "p3": "train"}[row["pair_id"]],
                       validation_status="accepted", reviewers=["fixture-a", "fixture-b"],
                       source_id="synthetic-fixture")
            if row["root_type"] == "nonce":
                row["screening_status"] = "passed"
        (self.root / "fixture.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in records), encoding="utf-8")
        return prepare_run(self.root / "pilot.toml", self.root / "fixture.jsonl",
                           self.root / "source.json", self.root / "runs")

    def cache(self, run):
        import numpy as np
        from turkish_morphology.probing.inputs import read_json

        manifest = read_json(run / "manifest.json")
        ids = read_json(run / "pilot_handoff.json")["cache_ids"]
        model = manifest["models"][0]
        layers = []
        rng = np.random.default_rng(10)
        for layer in range(13):
            path = self.root / f"{layer}.npy"
            np.save(path, rng.normal(size=(len(ids), 768)).astype(np.float32))
            layers.append(dict(layer=layer, ids=ids.copy(), file=path.name, sha256=sha256(path)))
        index = dict(checkpoint=model["checkpoint"], revision=model["revision"],
                     tokenizer_revision=model["revision"], pooling="mean", failures={}, layers=layers,
                     inputs={k: v["sha256"] for k, v in manifest["inputs"].items()})
        return index

    def test_train_only_transforms_and_tie_break(self):
        from turkish_morphology.probing.models import majority, select_classifier

        settings = dict(regularization_c=[10, 1], max_iter=200)
        y = ["b", "a"]
        self.assertEqual(majority(["a", "b"], y), "a")
        text, search = select_classifier(["az", "öz"], y, ["x", "y"], y, y,
                                         settings, 13, character=True)
        self.assertNotIn("x", text[0].vocabulary_)
        self.assertEqual(search["selected_c"], 1)
        vectors, _ = select_classifier([[0], [2]], y, [[100], [200]], y, y,
                                       settings, 13, character=False)
        self.assertEqual(vectors[0].mean_.tolist(), [1])

    def test_end_to_end_cli_with_frozen_layers(self):
        from turkish_morphology.probing.inputs import read_json
        from turkish_morphology.data.validation import load_jsonl

        run = self.prepare()
        path, out = self.root / "cache.json", self.root / "out"
        path.write_text(json.dumps(self.cache(run)), encoding="utf-8")
        self.assertEqual(main(["probe", str(run), "--cache", str(path), "--output", str(out)]), 0)
        metrics = read_json(out / "metrics.json")
        self.assertEqual(len(metrics), 5 * 15)
        self.assertEqual({m["layer"] for m in metrics}, {None, *range(13)})
        self.assertEqual(read_json(out / "evaluation.json")["status"], "scored")
        for row in read_json(out / "selection.json"):
            self.assertEqual(sum(row["train_support"].values()), 5 if "[psor]" in row["feature"] else 11)
        predictions = load_jsonl(out / "predictions.jsonl")
        self.assertEqual(len(predictions), 15 * 4 * (3 * 6 + 2 * 3))
        self.assertFalse(any(p["split"] == "train" for p in predictions))
        self.assertTrue(all(p["gold"] is not None for p in predictions))

    def test_selection_ignores_nonce_and_test_inputs(self):
        from turkish_morphology.probing.inputs import load_run
        from turkish_morphology.probing.runner import _fit

        _, config, records, handoff = load_run(self.prepare())
        task = handoff["tasks"]["Number"]
        plan = dict(model="char_ngram", feature="Number", seed=13)
        allowed = set(task["ids"]["fit"] + task["ids"]["dev_real"])
        # The selector must succeed with all test, dev nonce and audit rows inaccessible.
        restricted = {r["id"]: r for r in records if r["id"] in allowed}
        _, info = _fit(plan, task, restricted, {}, None, config["probe"])
        self.assertIn("selected_c", info)
        task["ids"]["dev_real"] = []
        fitted, info = _fit(plan, task, restricted, {}, None, config["probe"])
        self.assertIsNone(fitted)
        self.assertIn("skipped", info)

    def test_baselines_and_modified_snapshots(self):
        from turkish_morphology.probing.runner import evaluate
        from turkish_morphology.probing.inputs import read_json

        run = self.prepare()
        out = self.root / "out"
        evaluate(run, out)
        self.assertEqual(len(read_json(out / "metrics.json")), 10)
        with self.assertRaises(FileExistsError):
            evaluate(run, out)
        data = run / "dataset.jsonl"
        data.write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "dataset"):
            evaluate(run, self.root / "other")

    def test_layer_and_identity_checks(self):
        from turkish_morphology.probing.runner import evaluate

        run = self.prepare()
        index = self.cache(run)
        path = self.root / "cache.json"
        for key, value in (("revision", "wrong"), ("layers", index["layers"][:-1])):
            path.write_text(json.dumps({**index, key: value}), encoding="utf-8")
            with self.assertRaises(ValueError):
                evaluate(run, self.root / "unused", path)
        index["layers"][0]["ids"].reverse()
        path.write_text(json.dumps(index), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ID mismatch"):
            evaluate(run, self.root / "unused", path)
