"""Opt-in CPU checks. Requires the ML extra; no model download or research data."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import torch

from turkish_morphology.representations.extraction import (
    cache_identity, extract_cache, extract_vectors, read_cache, extract_prepared_cache,
)


REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
from test_research_integrity import SOURCE, release_fixture
from turkish_morphology.experiments import prepare_run
from turkish_morphology.probing.inputs import load_cache, load_run


class Tokenizer:
    is_fast = True
    padding_side = "right"
    unk_token_id = 1
    model_input_names = ["input_ids", "attention_mask"]

    def __call__(self, surface, **kwargs):
        # Gold values: ab -> token values 2,6; c -> token value 8.
        pieces = {"ab": ([2, 6], [(0, 1), (1, 2)]), "c": ([8], [(0, 1)]),
                  "x": ([1], [(0, 1)]), "long": ([2, 3, 4, 5], [(0, 1), (1, 2), (2, 3), (3, 4)])}
        ids, offsets = pieces.get(surface, ([2] * len(surface), [(i, i + 1) for i in range(len(surface))]))
        return {"input_ids": [100] + ids + [200],
                "offset_mapping": [(0, 0)] + offsets + [(0, 0)],
                "special_tokens_mask": [1] + [0] * len(ids) + [1],
                "attention_mask": [1] * (len(ids) + 2)}

    def convert_ids_to_tokens(self, ids):
        return [str(value) for value in ids]

    def pad(self, encodings, **kwargs):
        width = max(len(e["input_ids"]) for e in encodings)
        return {name: torch.tensor([e[name] + [0] * (width - len(e[name])) for e in encodings])
                for name in self.model_input_names}


class Encoder(torch.nn.Module):
    def __init__(self, nonfinite=False, layers=1, hidden_size=1):
        super().__init__()
        self.weight = torch.nn.Parameter(torch.tensor(1.0))
        self.config = SimpleNamespace(max_position_embeddings=64, num_hidden_layers=layers, hidden_size=hidden_size)
        self.nonfinite = nonfinite

    def forward(self, input_ids, attention_mask, **kwargs):
        assert not self.training and not torch.is_grad_enabled()
        h = input_ids.float().unsqueeze(-1) * self.weight
        if self.nonfinite:
            h[:] = float("nan")
        return SimpleNamespace(hidden_states=tuple((h + layer * 10).expand(-1, -1, self.config.hidden_size)
                                                   for layer in range(self.config.num_hidden_layers + 1)))


class ExtractionTests(unittest.TestCase):
    def run_extract(self, pooling="mean", batch_size=2, nonfinite=False):
        model = Encoder(nonfinite=nonfinite)
        weight = model.weight.detach().clone()
        result = extract_vectors(
            [{"id": "first", "surface": "ab"}, {"id": "unknown", "surface": "x"},
             {"id": "second", "surface": "c"}, {"id": "overlong", "surface": "long"}],
            Tokenizer(), model, pooling=pooling, batch_size=batch_size, max_length=5, device="cpu")
        self.assertTrue(torch.equal(weight, model.weight))
        self.assertFalse(model.weight.requires_grad)
        self.assertIsNone(model.weight.grad)
        return result

    def test_all_layers_gold_pooling_and_order_exclude_padding_specials(self):
        for pooling, expected in (("mean", [4, 8]), ("first", [2, 8]), ("last", [6, 8])):
            with self.subTest(pooling=pooling):
                vectors, accepted, excluded = self.run_extract(pooling)
                np.testing.assert_array_equal(vectors[:, 0, 0], expected)
                np.testing.assert_array_equal(vectors[:, 1, 0], np.array(expected) + 10)
                self.assertEqual(vectors.dtype, np.float32)
                self.assertEqual([e["id"] for e in accepted], ["first", "second"])
                self.assertEqual([e["reason"] for e in excluded],
                                 ["unknown_target_token", "would_truncate_target"])
                np.testing.assert_array_equal(vectors, self.run_extract(pooling, batch_size=1)[0])

    def test_nonfinite_hidden_states_fail(self):
        with self.assertRaisesRegex(ValueError, "Non-finite"):
            self.run_extract(nonfinite=True)

    def test_duplicate_ids_and_all_excluded_fail(self):
        for records, message in (([{"id": "x", "surface": "x"}], "Every"),
                                 ([{"id": "c", "surface": "c"}] * 2, "unique")):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                extract_vectors(records, Tokenizer(), Encoder(), pooling="mean",
                                batch_size=2, max_length=5, device="cpu")


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output = Path(self.tmp.name) / "cache"
        self.config = REPO / "configs/pilot.toml"
        self.dataset = REPO / "data/examples/nominal.jsonl"
        self.sources = REPO / "data/source_registry.json"

    def make_cache(self):
        with patch("transformers.AutoTokenizer.from_pretrained", return_value=Tokenizer()), \
             patch("transformers.AutoModel.from_pretrained", return_value=Encoder()):
            extract_cache(self.config, self.dataset, self.sources, self.output,
                          model_name="berturk", staging=True)
        self.identity = cache_identity(self.config, self.dataset, self.sources,
                                      model_name="berturk", device="cpu", staging=True)
        self.ids = ["example-real-001", "example-nonce-001"]

    def read(self, **kwargs):
        return read_cache(self.output, expected_identity=kwargs.get("identity", self.identity),
                          expected_ids=kwargs.get("ids", self.ids))

    def test_roundtrip_order_hash_and_identity_enforced(self):
        self.make_cache()
        vectors, examples, manifest = self.read()
        self.assertEqual(vectors.shape, (2, 2, 1))
        self.assertFalse(manifest["research_ready"])
        with self.assertRaisesRegex(ValueError, "order"):
            self.read(ids=self.ids[::-1])
        with self.assertRaisesRegex(ValueError, "identity"):
            self.read(identity={**self.identity, "tokenizer_revision": "changed"})
        with (self.output / "vectors.npy").open("ab") as stream:
            stream.write(b"corruption")
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.read()

    def test_staging_data_cannot_be_used_as_released_pilot(self):
        with self.assertRaisesRegex(ValueError, "validation failed"):
            extract_cache(self.config, self.dataset, self.sources, self.output, model_name="berturk")
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(manifest["status"], "failed")
        self.assertFalse((self.output / "vectors.npy").exists())

    def test_existing_output_never_overwritten(self):
        self.output.mkdir()
        with self.assertRaises(FileExistsError):
            extract_cache(self.config, self.dataset, self.sources, self.output, model_name="berturk", staging=True)

    def test_prepared_pilot_export_consumed_with_paired_exclusions(self):
        records = release_fixture()
        dataset = Path(self.tmp.name) / "release.jsonl"
        dataset.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8")
        sources = Path(self.tmp.name) / "sources.json"
        sources.write_text(json.dumps(SOURCE))
        run = prepare_run(self.config, dataset, sources, Path(self.tmp.name) / "runs")

        class FailingTokenizer(Tokenizer):
            def __call__(self, surface, **kwargs):
                encoded = super().__call__(surface, **kwargs)
                if surface == records[3]["surface"]:
                    encoded["input_ids"][1] = self.unk_token_id
                return encoded

        with patch("transformers.AutoTokenizer.from_pretrained", return_value=FailingTokenizer()), \
             patch("transformers.AutoModel.from_pretrained", return_value=Encoder(layers=12, hidden_size=768)):
            index_path = extract_prepared_cache(run, self.output)
        manifest, config, checked_records, original = load_run(run)
        handoff, layers = load_cache(index_path, manifest, config, checked_records, original)
        self.assertEqual(set(layers), set(range(13)))
        self.assertEqual(handoff["exclusions"], {records[2]["id"]: "paired alignment failure",
                                               records[3]["id"]: "unknown_target_token"})
        self.assertEqual(handoff["cache_ids"], [records[i]["id"] for i in (0, 4, 5)])
        self.assertEqual(layers[0].shape, (3, 768))
        # A training nonce is an audit row, never a fit/cache row for the probe.
        self.assertNotIn(records[1]["id"], handoff["cache_ids"])
        with index_path.open("r") as stream:
            index = json.load(stream)
        with (self.output / index["layers"][0]["file"]).open("ab") as stream:
            stream.write(b"changed")
        with self.assertRaisesRegex(ValueError, "checksum"):
            load_cache(index_path, manifest, config, checked_records, original)


if __name__ == "__main__":
    unittest.main()
