"""Alignment failures that would silently invalidate morphology comparisons."""

from copy import deepcopy
import unittest

from turkish_morphology.representations.alignment import AlignmentError, align_word


class AlignmentTests(unittest.TestCase):
    def setUp(self):
        self.encoding = {"input_ids": [2, 10, 11, 3, 0],
                         "offset_mapping": [(0, 0), (0, 3), (3, 6), (0, 0), (0, 0)],
                         "special_tokens_mask": [1, 0, 0, 1, 1],
                         "attention_mask": [1, 1, 1, 1, 0]}

    def align(self, encoding=None, surface="göller", max_length=8):
        return align_word(surface, self.encoding if encoding is None else encoding,
                          unknown_id=1, max_length=max_length)

    def test_turkish_unicode_offsets_exclude_specials_and_padding(self):
        self.assertEqual(self.align(), [1, 2])

    def test_partial_target_cannot_pass_as_complete(self):
        for span in ((4, 6), (3, 5)):
            with self.subTest(span=span):
                encoded = deepcopy(self.encoding)
                encoded["offset_mapping"][2] = span
                with self.assertRaisesRegex(AlignmentError, "incomplete"):
                    self.align(encoded)

    def test_unknown_piece_rejects_whole_word(self):
        self.encoding["input_ids"][2] = 1
        with self.assertRaisesRegex(AlignmentError, "unknown"):
            self.align()

    def test_overlength_word_is_rejected_before_truncation(self):
        with self.assertRaisesRegex(AlignmentError, "would_truncate"):
            self.align(max_length=4)

    def test_missing_target_special_token_cannot_fill_coverage(self):
        self.encoding["special_tokens_mask"][2] = 1
        with self.assertRaisesRegex(AlignmentError, "incomplete"):
            self.align()

    def test_invalid_offsets_and_misaligned_metadata_fail(self):
        for span in ((-1, 6), (3, 7), (3, 3)):
            with self.subTest(span=span):
                self.encoding["offset_mapping"][2] = span
                with self.assertRaisesRegex(AlignmentError, "offset"):
                    self.align()
        self.encoding["attention_mask"].pop()
        with self.assertRaisesRegex(AlignmentError, "inconsistent"):
            self.align()

    def test_context_is_rejected_until_context_alignment_is_implemented(self):
        with self.assertRaisesRegex(AlignmentError, "isolated"):
            self.align(surface="bu göller")


if __name__ == "__main__":
    unittest.main()
