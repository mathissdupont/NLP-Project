"""Synthetic screening checks. No network or external data needed."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from turkish_morphology.data.screening import screen
from turkish_morphology.data.validation import load_jsonl, validate_records


DATA = Path(__file__).resolve().parents[1] / "data"


class ScreeningTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.registry = json.loads((DATA / "source_registry.json").read_text(encoding="utf-8"))
        self.sources = {s["source_id"]: s for s in self.registry["sources"]}
        self.records = load_jsonl(DATA / "examples/nominal.jsonl")
        self.corpus = Path(directory.name) / "tokens"
        self.dictionary = Path(directory.name) / "dictionary"
        corpus = (
            "# text = zöp\n"
            "1-2\tzöp\t_\t_\t_\t_\t_\t_\t_\t_\n"
            "1\tZO\u0308PLERİMİZDEN\tZÖP\tNOUN\t_\t_\t_\t_\t_\t_\n"
            "2\tZöp\tzöp\tNOUN\t_\t_\t_\t_\t_\t_\n"
        )
        for path, key, content in (
            (self.corpus, "ud-tr-gb", corpus),
            (self.dictionary, "zemberek-master", "zöplü\nZÖP [P:Noun]\nIŞIK\n"),
        ):
            path.write_bytes(content.encode())
            self.sources[key]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()

    def rows(self):
        return list(screen(self.records, self.registry, self.corpus, self.dictionary))

    def test_exact_queries_include_each_surface_and_root_once_per_source(self):
        bare = deepcopy(self.records[1])
        bare.update(id="bare", surface="zöp", segments=["zöp"], morphemes=[])
        bare["features"].update(Number="Sing", Case="Nom", Possession="No")
        bare["features"].update({"Person[psor]": None, "Number[psor]": None})
        self.records.append(bare)
        before = deepcopy(self.records)
        rows = self.rows()
        self.assertEqual(len(rows), 6)
        self.assertEqual(self.records, before)
        hits = {(r["example_id"], r["source_id"]): r["hits"] for r in rows}
        self.assertEqual(hits[None, "ud-tr-gb"], 2)
        self.assertEqual(hits[None, "zemberek-master"], 1)
        self.assertEqual(hits["example-nonce-001", "ud-tr-gb"], 1)
        self.assertEqual(hits["example-nonce-001", "zemberek-master"], 0)
        self.assertEqual(hits["bare", "zemberek-master"], 1)

    def test_dotless_i_and_zero_hits(self):
        self.records[1].update(root="ışık", surface="ışıklarımızdan",
                               segments=["ışık", "lar", "ımız", "dan"])
        self.assertEqual([r["hits"] for r in self.rows()], [0, 1, 0, 0])

    def test_changed_resource_and_unapproved_use_stop_screening(self):
        self.dictionary.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.rows()
        self.sources["ud-tr-gb"]["approved_for_research"] = False
        with self.assertRaisesRegex(ValueError, "not approved"):
            self.rows()

    def test_release_respects_source_roles(self):
        for source, kind in (("zemberek-master", "real"), ("ud-tr-gb", "nonce"),
                             ("pilot-nonce-v1", "real")):
            with self.subTest(source=source):
                record = next(r for r in self.records if r["root_type"] == kind)
                record["source_id"] = source
                report = validate_records([record], sources=self.registry, release=True)
                self.assertTrue(any("record root type" in e for e in report.errors))
