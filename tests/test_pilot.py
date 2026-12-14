"""Offline pilot checks on invented fixtures. No human judgments or downloaded data."""

from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from turkish_morphology.data.nominal import inflect, paradigm
from turkish_morphology.data.pilot import build, candidate, choose_nonce, read_roots, stratum
from turkish_morphology.data.validation import load_jsonl, validate_records
from turkish_morphology.experiments import sha256


class NominalTests(unittest.TestCase):
    def test_harmony_buffers_and_order(self):
        for root, number, possessor, case, segments in [
            ("göl", "Plur", "1PL", "Abl", "göl-ler-imiz-den"),
            ("kutu", "Sing", "3SG", "Loc", "kutu-su-nda"),
            ("taş", "Sing", None, "Loc", "taş-ta"),
            ("gün", "Sing", "2PL", "Gen", "gün-ünüz-ün"),
            ("masa", "Sing", None, "Gen", "masa-nın"),
            ("oda", "Sing", None, "Acc", "oda-yı"),
            ("köy", "Sing", "3PL", "Dat", "köy-leri-ne"),
            ("kol", "Plur", "3PL", "Nom", "kol-lar-ı"),
            ("yol", "Sing", "1SG", "Nom", "yol-um"),
        ]:
            with self.subTest(segments=segments):
                result = inflect(root, number, possessor, case)
                self.assertEqual(result["segments"], segments.split("-"))

    def test_full_paradigm_exposes_hidden_competitors(self):
        forms = paradigm("ev")
        self.assertEqual(len(forms), 84)
        counts = Counter(row["surface"] for row in forms.values())
        self.assertEqual(counts["evi"], 2)
        self.assertEqual(counts["evin"], 2)
        self.assertGreater(counts["evleri"], 2)

    def test_retry_when_only_inflection_hits(self):
        attempts = []
        first = candidate("kalem", 42, 1)
        indexes = {"test": Counter([first + "lerimizden"])}
        chosen, _ = choose_nonce("kalem", "p", 42, indexes, {"kalem"}, attempts)
        self.assertNotEqual(chosen, first)
        self.assertEqual(attempts[0]["rejection"], "exact-hit")
        self.assertEqual(stratum(chosen), stratum("kalem"))


class PilotTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.corpus = self.base / "fixture.conllu"
        self.dictionary = self.base / "fixture.dict"
        self.config = self.base / "fixture.json"
        self.registry = self.base / "sources.json"
        roots = "dalan tabaş sala belen meleş sele bolun tofuş tolu pölün tülüş zülü".split()
        lines = ["# sent_id = test"]
        tokens = []
        for i, root in enumerate(roots, 1):
            lines.append(f"{i}\t{root}\t{root}\tNOUN\t_\t_\t_\t_\t_\t_")
            tokens.append(["test", i])
        self.corpus.write_text("\n".join(lines), encoding="utf-8")
        self.dictionary.write_text("deneme\n", encoding="utf-8")
        self.config.write_text(json.dumps({"version": "test", "seed": 13, "tokens": tokens}))
        sources = [
            {"source_id": key, "approved_for_research": True, "version": "fixture",
             "sha256": sha256(path)}
            for key, path in (("ud-tr-gb", self.corpus), ("zemberek-master", self.dictionary))
        ]
        sources.append({"source_id": "pilot-nonce-v1"})
        self.registry.write_text(json.dumps({"sources": sources}))

    def run_build(self, name):
        return build(self.config, self.registry, self.corpus, self.dictionary, self.base / name)

    def test_replay_and_no_overwrite(self):
        first = self.run_build("a")
        self.assertEqual(first["file_sha256"], self.run_build("b")["file_sha256"])
        with self.assertRaises(FileExistsError):
            self.run_build("a")

    def test_provenance_and_hash_fail_closed(self):
        with self.assertRaises(ValueError):
            read_roots(self.corpus, [["test", 99]])
        with self.assertRaises(ValueError):
            read_roots(self.corpus, [["test", 1], ["test", 1]])
        self.dictionary.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.run_build("bad")
        self.assertFalse((self.base / "bad").exists())

    def test_candidates_paired_unambiguous_and_pending(self):
        manifest = self.run_build("run")
        directory = self.base / "run"
        rows = load_jsonl(directory / "candidates.jsonl")
        self.assertTrue(validate_records(rows).valid)
        self.assertEqual(manifest["support"]["real"], manifest["support"]["nonce"])
        self.assertEqual(manifest["support"]["real"]["possessor_bundles"]["3PL"], 0)
        self.assertEqual(len(manifest["exclude_from_main_test"]), 24)
        self.assertEqual(len(rows) // 2 + manifest["rows"]["exclusions"], 12 * 84)
        self.assertEqual(manifest["rows"]["screening"], 2 * (12 + len(rows) // 2))
        for real, nonce in zip(rows[::2], rows[1::2], strict=True):
            self.assertEqual(real["features"], nonce["features"])
            self.assertEqual(real["pair_id"], nonce["pair_id"])
            self.assertEqual(real["segments"][1:], nonce["segments"][1:])
            self.assertEqual(nonce["screening_status"], "pending")
        for row in rows:
            self.assertEqual(row["reviewers"], [])
            self.assertEqual(row["split"], "unassigned")
            self.assertEqual(row["validation_status"], "pending")
            self.assertNotIn("POSS_3PL", row["morphemes"])
        template = load_jsonl(directory / "review-template.jsonl")
        self.assertEqual({r["example_id"] for r in template}, {r["id"] for r in rows})
        self.assertTrue(all(r["decision"] is None and not any(r["features"].values())
                            for r in template))
