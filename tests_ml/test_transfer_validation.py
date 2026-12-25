"""Synthetic F10 reproducers: no checkpoints, downloads, or corpus inputs.

Invalid words must be filtered before padding or forwarding the BOUN adapter.
"""

import importlib
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import torch


class PaddedTokenizer:
    is_fast = True
    padding_side = "right"
    unk_token_id = 1
    model_input_names = ["input_ids", "attention_mask"]

    def __call__(self, words, **kwargs):
        width = max(len(word) + 2 for word in words) if kwargs.get("padding") else 0
        batch = {key: [] for key in (
            "input_ids", "attention_mask", "special_tokens_mask", "offset_mapping")}
        for word in words:
            n = len(word)
            pad = max(0, width - n - 2)
            batch["input_ids"].append([100] + list(range(2, n + 2)) + [200] + [0] * pad)
            batch["attention_mask"].append([1] * (n + 2) + [0] * pad)
            batch["special_tokens_mask"].append([1] + [0] * n + [1] * (pad + 1))
            batch["offset_mapping"].append(
                [(0, 0)] + [(i, i + 1) for i in range(n)] + [(0, 0)] * (pad + 1))
        return batch

    def pad(self, inputs, **kwargs):
        width = max(len(row["input_ids"]) for row in inputs)
        return {k: torch.tensor([row[k] + [0] * (width - len(row[k])) for row in inputs])
                for k in self.model_input_names}


class RecordingEncoder:
    def __init__(self):
        self.widths = []

    def eval(self):
        return self

    def __call__(self, input_ids, attention_mask, **kwargs):
        self.widths.append(input_ids.shape[1])
        if input_ids.shape[1] > 512:
            raise IndexError("Synthetic encoder position capacity exceeded")
        hidden = input_ids.float().unsqueeze(-1)
        return SimpleNamespace(hidden_states=tuple(hidden + 10 * i for i in range(13)))


class TransferValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = Path(__file__).resolve().parents[1] / "paper/verified"
        sys.path.insert(0, str(folder))
        try:
            cls.transfer = importlib.import_module("transfer")
        finally:
            sys.path.pop(0)

    def represent(self, words, tokenizer=None):
        encoder = RecordingEncoder()
        with patch.object(self.transfer.AutoTokenizer, "from_pretrained", return_value=tokenizer or PaddedTokenizer()), \
             patch.object(self.transfer.AutoModel, "from_pretrained", return_value=encoder):
            vectors = self.transfer.represent(
                {"name": "berturk", "checkpoint": "synthetic", "revision": "0" * 40}, words)
        return vectors, encoder.widths

    def test_short_words_pool_only_targets_at_selected_layer(self):
        vectors, widths = self.represent(["ab", "c"])
        np.testing.assert_array_equal(vectors["ab"][0], [22.5])
        np.testing.assert_array_equal(vectors["ab"][1], [23.0])
        np.testing.assert_array_equal(vectors["c"][0], [22.0])
        self.assertEqual(widths, [4])

    def test_exact_limit_includes_two_special_tokens(self):
        word = "a" * 62
        vectors, widths = self.represent(["ab", word])
        self.assertEqual(set(vectors), {"ab", word})
        self.assertEqual(widths, [64])

    def test_overlength_neighbor_does_not_remove_valid_short_word(self):
        alone, _ = self.represent(["ab"])
        together, _ = self.represent(["ab", "a" * 63])
        self.assertEqual(set(together), {"ab"})
        np.testing.assert_array_equal(together["ab"], alone["ab"])

    def test_overlength_word_is_rejected_before_forward(self):
        vectors, widths = self.represent(["a" * 63])
        self.assertEqual(vectors, {})
        self.assertEqual(widths, [])

    def test_encoder_position_overflow_does_not_crash_valid_neighbor(self):
        vectors, widths = self.represent(["ab", "a" * 511])
        self.assertEqual(set(vectors), {"ab"})
        self.assertEqual(widths, [4])

    def test_filtering_preserves_order_across_batch_boundary(self):
        words = [chr(97 + i // 26) + chr(97 + i % 26) for i in range(64)]
        inputs = words[:63] + ["a" * 63] + words[63:]
        vectors, widths = self.represent(inputs)
        self.assertEqual(list(vectors), words)
        self.assertEqual(widths, [4, 4])

    def test_unknown_and_incomplete_words_are_filtered_before_forward(self):
        class InvalidTokenizer(PaddedTokenizer):
            def __call__(self, words, **kwargs):
                batch = super().__call__(words, **kwargs)
                for j, word in enumerate(words):
                    if word == "ab":
                        batch["input_ids"][j][1] = self.unk_token_id
                    elif word == "cd":
                        batch["offset_mapping"][j][1] = (1, 2)
                return batch

        vectors, widths = self.represent(["ab", "cd", "ef"], InvalidTokenizer())
        self.assertEqual(list(vectors), ["ef"])
        self.assertEqual(widths, [4])


if __name__ == "__main__":
    unittest.main()
