"""Synthetic decisions only. No votes for real candidates are created by these tests."""

from argparse import Namespace
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_pilot_support import examples
from turkish_morphology.data.pilot_release import exploratory_subset, partition, run
from turkish_morphology.data.review import compare
from turkish_morphology.data.validation import validate_records, load_jsonl
from turkish_morphology.experiments import sha256


def decisions(records, reviewer, digest="fixture"):
    return [
        dict(example_id=r["id"], pair_id=r["pair_id"], surface=r["surface"], slot=reviewer[-1].upper(),
             reviewer_id=reviewer, timestamp_utc="2026-12-14T00:00:00Z",
             candidate_sha256=digest, evidence_ref="manifest.json", evidence_checked=True,
             decision="accept", reason="Synthetic unit test", segments=r["segments"],
             morphemes=r["morphemes"], features=r["features"])
        for r in records
    ]


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.rows = examples()
        self.first = decisions(self.rows, "fixture-a")
        self.second = deepcopy(decisions(self.rows, "fixture-b"))
        self.sources = {"sources": [dict(source_id="test", title="fixture", location="local",
                                         version="test", license="test", redistribution="test",
                                         role="synthetic", approved_for_research=True)]}

    def review(self):
        return compare(self.rows, "fixture", self.first, self.second)

    def split(self):
        return partition(self.rows, self.review(), self.sources, seed=13, dev=1, test=1)

    def test_missing_duplicate_stale_or_invalid_evidence(self):
        for field, value in (("timestamp_utc", "2026-01-01"), ("evidence_checked", False),
                             ("candidate_sha256", "old"), ("reason", " "), ("surface", "wrong")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(self.rows, "fixture", self.first, [dict(self.second[0], **{field: value})])
        with self.assertRaisesRegex(ValueError, "repeated"):
            compare(self.rows, "fixture", self.first, self.second * 2)
        with self.assertRaisesRegex(ValueError, "Mixed"):
            compare(self.rows, "fixture", self.first, self.second[:1] + self.first[1:])
        with self.assertRaisesRegex(ValueError, "distinct"):
            compare(self.rows, "fixture", self.first, self.first)
        with self.assertRaisesRegex(ValueError, "independent"):
            compare(self.rows, "fixture", self.first, [dict(v, slot="A") for v in self.second])

    def test_three_reviewers_and_no_majority_override(self):
        third = deepcopy(decisions(self.rows, "fixture-c"))
        def compare_all():
            return compare(self.rows, "fixture", self.first, self.second, third)

        data, _ = partition(self.rows, compare_all(), self.sources, seed=13, dev=1, test=1)
        self.assertEqual(data[0]["reviewers"], ["fixture-a", "fixture-b", "fixture-c"])
        third[0]["decision"] = "reject"
        third[1]["features"]["Case"] = "Nom"
        third.pop()
        report = compare_all()
        self.assertEqual(set(report["pending"].values()),
                         {"missing", "disagreement", "analysis_mismatch"})
        with self.assertRaisesRegex(ValueError, "unresolved"):
            partition(self.rows, report, self.sources, seed=13, dev=1, test=1)
        with self.assertRaisesRegex(ValueError, "distinct"):
            compare(self.rows, "fixture", self.first, self.second,
                    [dict(v, reviewer_id="FIXTURE-B") for v in third])

    def test_novel_bundle_cannot_enter_dev_or_test_even_when_labels_are_supported(self):
        from turkish_morphology.data.pilot_support import eligible_partitions
        # Only p0 has plural nominatives, while all families support plural and nominative.
        for kind, root in (("real", "masa"), ("nonce", "baza")):
            row = deepcopy(next(r for r in self.rows if r["id"] == f"0-{kind}-Nom"))
            row.update(id=f"new-{kind}", surface=root + "lar", segments=[root, "lar"],
                       morphemes=["PL"])
            row["features"]["Number"] = "Plur"
            self.rows.append(row)
        eligible = list(eligible_partitions(self.rows, 1, 1))
        self.assertEqual(len(eligible), 2)
        self.assertTrue(all("p0" in p["train"] for p in eligible))

    def test_pending_never_freezes(self):
        self.second[0]["decision"] = "reject"
        self.first[1]["decision"] = self.second[1]["decision"] = "unsure"
        self.second[2]["features"]["Case"] = "Nom"
        self.second.pop()
        report = self.review()
        self.assertEqual(set(report["pending"].values()),
                         {"missing", "unsure", "disagreement", "analysis_mismatch"})
        with self.assertRaisesRegex(ValueError, "unresolved"):
            self.split()

    def test_exploration_keeps_original_pending_and_defers_the_partner(self):
        third = decisions(self.rows, "fixture-c")
        third[0]["decision"] = "unsure"
        logs = [self.first, self.second, third]
        report = compare(self.rows, "fixture", *logs)
        before = deepcopy((report, logs))
        kept, subset, omitted = exploratory_subset(self.rows, "fixture", logs, report)
        self.assertEqual(omitted[self.rows[0]["id"]], "disagreement")
        self.assertEqual(Counter(omitted.values()), {"paired exclusion": 1, "disagreement": 1})
        self.assertEqual(len(kept), len(self.rows) - 2)
        self.assertEqual(subset["counts"], {"accept": len(kept)})
        self.assertEqual((report, logs), before)
        with self.assertRaisesRegex(ValueError, "unresolved"):
            partition(self.rows, report, self.sources, seed=42, dev=1, test=1)
        for invalid in (logs[:2], [self.first, self.second, third[:-1]]):
            with self.assertRaisesRegex(ValueError, "three complete"):
                exploratory_subset(self.rows, "fixture", invalid, compare(self.rows, "fixture", *invalid))

    def test_consensus_rejection_is_symmetric_and_input_stays_pending(self):
        self.first[0]["decision"] = self.second[0]["decision"] = "reject"
        before = deepcopy(self.rows)
        self.second.reverse()
        data, audit = self.split()
        self.assertEqual(self.rows, before)
        self.assertEqual(len(data), len(self.rows) - 2)
        self.assertFalse(any(r["id"] in ("0-real-Nom", "0-nonce-Nom") for r in data))
        self.assertTrue(validate_records(data, release=True, sources=self.sources).valid)
        self.assertEqual((data, audit), self.split())
        self.assertEqual(sum(map(len, audit["pairs"].values())), 4)
        for ids in audit["fit_ids"].values():
            self.assertTrue(all("-real-" in name for name in ids))
        self.assertIn("real_allomorphs", audit["coverage"]["dev"])

    def test_no_fallback_when_class_support_is_lost(self):
        for votes in self.first, self.second:
            for vote in votes:
                if vote["features"]["Case"] == "Gen":
                    vote["decision"] = "reject"
        with self.assertRaisesRegex(ValueError, "No allocation"):
            self.split()


class PilotWorkflowTests(unittest.TestCase):
    def test_replay_and_release_are_versioned_and_non_overwriting(self):
        from test_pilot import PilotTests
        from turkish_morphology.data.pilot import build

        fixture = PilotTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        base = fixture.base
        corpus, dictionary = base / "tr_gb-ud-test.conllu", base / "master-dictionary.dict"
        corpus.write_bytes(fixture.corpus.read_bytes())
        dictionary.write_bytes(fixture.dictionary.read_bytes())
        registry = json.loads(fixture.registry.read_text())
        for source in registry["sources"]:
            source.update(title="fixture", location="local", version="test", license="test",
                          redistribution="test", role="synthetic", approved_for_research=True)
        fixture.registry.write_text(json.dumps(registry))
        args = Namespace(action="forms", reviewers=2, pilot=base / "pending", raw=base, config=fixture.config,
                         sources=fixture.registry, output=base / "forms", dev_pairs=2, test_pairs=2,
                         protocol_ref="synthetic-only", seed=13, logs=[base / "a", base / "b"])
        manifest = build(args.config, args.sources, corpus, dictionary, args.pilot)
        result = run(args)
        self.assertEqual(result["blank_forms"], 2)
        html = (args.output / "review-A.html").read_text(encoding="utf-8")
        self.assertNotIn('"root_type":', html)
        self.assertNotIn('"decision": "accept"', html)
        def embedded(name):
            line = next(line for line in html.splitlines() if line.startswith(f"const {name}="))
            return json.loads(line.split("=", 1)[1].removesuffix(";"))

        self.assertEqual(embedded("rows"), load_jsonl(args.pilot / "review-template.jsonl"))
        pairs = embedded("evidence")
        for item in load_jsonl(args.pilot / "inventory.jsonl"):
            pair = pairs[item["pair_id"]]
            self.assertEqual(pair["lemma"], item["lemma"])
            self.assertEqual(pair["form"], item["lemma"])  # Fixture source uses bare nouns.
            self.assertEqual(pair["nonce"], item["nonce"])
            self.assertEqual(pair["sentence"], item["sentence_id"])
            self.assertEqual(pair["token"], item["token_id"])
            self.assertTrue(pair["attempts"])
            self.assertIn("ambiguous", pair["excluded"])
        for check in load_jsonl(args.pilot / "screening.jsonl"):
            actual = pairs[check["pair_id"]]["checks"][check["example_id"] or "root"]
            self.assertEqual(actual["query"], check["query"])
            self.assertEqual(actual[check["source_id"]], check["hits"])
        self.assertNotIn('"bundle":', html)
        self.assertIn('id="proof" hidden', html)
        rows = load_jsonl(args.pilot / "candidates.jsonl")
        for path in args.logs:
            votes = decisions(rows, "fixture-" + path.name, result["candidate_sha256"])
            path.write_text("".join(json.dumps(x) + "\n" for x in votes), encoding="utf-8")
        args.action, args.output = "compare", base / "report.json"
        self.assertEqual(run(args)["accept"], len(rows))
        args.action, args.output = "freeze", base / "release"
        first = run(args)
        self.assertEqual(first["dataset_sha256"], sha256(args.output / "dataset.jsonl"))
        audit = json.loads((args.output / "split.json").read_text(encoding="utf-8"))
        self.assertEqual(audit["exclude_from_main_test"], manifest["exclude_from_main_test"])
        self.assertEqual(audit["eligible_allocations"], 864)
        with self.assertRaises(FileExistsError):
            run(args)
        args.output = base / "repeat"
        self.assertEqual(first, run(args))
        (args.pilot / "screening.jsonl").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "Changed pilot evidence"):
            run(args)
