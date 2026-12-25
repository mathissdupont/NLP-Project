"""Recount BOUN case support and ending types without fitting or loading models."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
CASES = {"Nom", "Acc", "Dat", "Loc", "Abl", "Gen"}


def check(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected}, found {actual}")


def count(path, digest):
    data = path.read_bytes()
    check(path.name, hashlib.sha256(data).hexdigest(), digest)
    eligible = Counter()
    support = Counter()
    endings = defaultdict(Counter)
    sentences = set()
    for i, block in enumerate(data.decode("utf8").strip().split("\n\n")):
        for line in block.splitlines():
            fields = line.split("\t")
            if len(fields) != 10 or not fields[0].isdigit() or fields[3] != "NOUN":
                continue
            case = next((f[5:] for f in fields[5].split("|") if f.startswith("Case=")), None)
            if case not in CASES:
                continue
            eligible[case] += 1
            word = fields[1]
            if word.isalpha():
                support[case] += 1
                endings[word[-2:]][case] += 1
                sentences.add(i)
    return eligible, support, endings, len(sentences)


def verify(dev_path, test_path):
    dev = json.loads((HERE / "diagnostic.json").read_text(encoding="utf8"))
    archive = HERE.parents[1] / "reports" / "D016" / "results.json"
    test = json.loads(archive.read_text(encoding="utf8"))["test"]
    eligible, support, endings, _ = count(dev_path, dev["boun_dev_sha256"])
    check("dev candidates", eligible, dev["boun_dev"]["support"])
    alpha = dev["boun_alphabetic"]
    check("dev cases", support, alpha["support"])
    check("dev endings", len(endings), alpha["distinct"])
    check("dev lengths", Counter(map(len, endings)), {1: 3, 2: 261})
    check("dev ambiguous bigrams", sum(len(e) == 2 and len(v) > 1 for e, v in endings.items()),
          alpha["multi_case"])
    print(f"Dev: {support.total()} tokens, 261 bigrams, 3 single letters, "
          f"{alpha['multi_case']} ambiguous bigrams")

    eligible, support, endings, sentences = count(test_path, test["source_sha"])
    check("test candidates", eligible.total(), test["eligible"])
    check("test sentences", sentences, test["berturk_minus_end2"]["sentences"])
    check("test cases", support, test["scores"]["common"]["end2"]["support"])
    # Cell minima determine counts independently of which tokens break ties.
    balanced = Counter()
    ceiling = 0
    ambiguous = 0
    for ending, counts in endings.items():
        if len(ending) == 2 and len(counts) > 1:
            ambiguous += 1
            minimum = min(counts.values())
            ceiling += minimum
            balanced.update(dict.fromkeys(counts, minimum))
    check("test ambiguous bigrams", ambiguous, test["balanced_endings"])
    check("balanced cases", balanced, test["scores"]["balanced"]["end2"]["support"])
    check("accuracy ceiling", ceiling / balanced.total(), test["ceiling"])
    print(f"Test: {support.total()} tokens in {sentences} sentences, "
          f"{ambiguous} ambiguous bigrams, ceiling {ceiling}/{balanced.total()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dev", type=Path)
    parser.add_argument("test", type=Path)
    args = parser.parse_args()
    verify(args.dev, args.test)
