"""Frozen D016 test transfer. Store only model labels and row digest in a private cache."""
import argparse
import hashlib
from pathlib import Path

from diagnostic import CASES, RUN, labels, read, sha256
from turkish_morphology.publication.short_run import write

TEST = Path(".cache/tr_boun-ud-test.conllu")
TEST_SHA = "c7f234f6a7c1b7025f8cab9025239286836e971b653fb1dd3f266a84ac74dbeb"
PLAN = Path("reports/D016/plan.md")


def source_rows():
    if sha256(TEST) != TEST_SHA:
        raise ValueError("Unexpected UD Turkish BOUN test version")
    for sentence, block in enumerate(TEST.read_text(encoding="utf8").strip().split("\n\n")):
        for line in block.splitlines():
            fields = line.split("\t")
            if len(fields) != 10 or not fields[0].isdigit() or fields[3] != "NOUN":
                continue
            features = dict(k.split("=", 1) for k in fields[5].split("|") if "=" in k)
            if features.get("Case") in CASES:
                yield dict(surface=fields[1], root=fields[2], features=features,
                           sentence=sentence, word_id=int(fields[0]))


def digest(rows):
    keys = [f"{r['sentence']}|{r['word_id']}" for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("Repeated sentence and token ID")
    return hashlib.sha256("\n".join(keys).encode()).hexdigest()


def prepare(path):
    from transfer import evaluate
    if path.exists():
        raise FileExistsError(path)
    rows, unseen, predictions, params = evaluate(list(source_rows()))
    write(path, dict(test=TEST_SHA, plan=sha256(PLAN), split=sha256(RUN / "split.json"),
                     order=digest(rows), aligned=[[r["sentence"], r["word_id"]] for r in rows],
                     novel=unseen, regularization=params,
                     predictions={k:v.tolist() for k,v in predictions.items()}))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("private_output", type=Path)
    prepare(cli.parse_args().private_output)
