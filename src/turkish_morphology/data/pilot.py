"""Construct local pending pilot material. Never assign splits or reviewer decisions."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from ..experiments import git_state, sha256
from .nominal import CASES, NUMBERS, POSSESSORS, VOWELS, VOICELESS, last_vowel, paradigm
from .screening import build_index, screen

# Keep the annotation workload small. Detect collisions over all 84 bundles first.
PANEL = {
    ("Sing", None, "Nom"), ("Sing", None, "Dat"), ("Sing", None, "Loc"),
    ("Plur", None, "Nom"), ("Plur", None, "Abl"), ("Plur", None, "Dat"),
    ("Sing", "1SG", "Acc"), ("Plur", "1SG", "Gen"),
    ("Sing", "1PL", "Abl"), ("Plur", "1PL", "Loc"),
    ("Sing", "2PL", "Gen"), ("Plur", "2PL", "Acc"),
    ("Sing", None, "Acc"), ("Sing", "2SG", "Loc"),
    ("Sing", "3SG", "Nom"), ("Sing", "3SG", "Dat"), ("Sing", "3SG", "Gen"),
}
LABELS = {
    "Number": NUMBERS, "Case": CASES, "Possession": ("Yes", "No"),
    "Person[psor]": ("1", "2", "3"), "Number[psor]": NUMBERS,
}


def read_roots(path: Path, tokens: list) -> list[str]:
    """Resolve ordered sentence/token coordinates only in the checked corpus."""
    nouns = {}
    sentence = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("# sent_id = "):
            sentence = line.split(" = ", 1)[1]
        fields = line.split("\t")
        if len(fields) == 10 and fields[0].isdigit() and fields[3] == "NOUN":
            nouns[sentence, int(fields[0])] = fields[2]
    roots = []
    for sentence, index in tokens:
        root = nouns.get((sentence, index))
        if (not root or not root.isalpha() or not root.islower() or root in roots
                or not any(c in VOWELS for c in root)):
            raise ValueError(f"Invalid or repeated noun at {sentence}/{index}")
        roots.append(root)
    return roots


def candidate(root: str, seed: int, attempt: int) -> str:
    """Replace syllable onsets deterministically. Keep vowels and codas."""
    letters = list(root)
    for i, char in enumerate(root[:-1]):
        if char in VOWELS or root[i + 1] not in VOWELS:
            continue
        choices = "bcçdfghklmnprstvyzş".replace(char, "")
        key = f"{seed}:{root}:{attempt}:{i}".encode()
        letters[i] = choices[int.from_bytes(hashlib.sha256(key).digest(), "big") % len(choices)]
    return "".join(letters)


def stratum(root: str) -> str:
    group = next(g for g in ("aı", "ei", "ou", "öü") if last_vowel(root) in g)
    ending = "vowel" if root[-1] in VOWELS else "voiceless" if root[-1] in VOICELESS else "other"
    return f"{group}-{ending}"


def choose_nonce(root, pair_id, seed, indexes, used, attempts):
    for attempt in range(1, 101):
        nonce = candidate(root, seed, attempt)
        forms = paradigm(nonce)
        surfaces = sorted({form["surface"] for form in forms.values()})
        hits = [(key, word, counts[word]) for key, counts in indexes.items()
                for word in surfaces if counts[word]]
        reason = None
        if nonce in used:
            reason = "repeated-root"
        elif hits:
            reason = "exact-hit"
        attempts.append({
            "pair_id": pair_id, "seed": seed, "attempt": attempt, "nonce": nonce,
            "edits": [[i, a, b] for i, (a, b) in enumerate(zip(root, nonce)) if a != b],
            "queries_per_source": len(surfaces), "hits": hits, "rejection": reason,
        })
        if not reason:
            return nonce, forms
    raise ValueError(f"No match for {pair_id}. Replace the pair and version the inputs.")


def generate(config, roots, indexes, *, panel=PANEL, pair_offset=0, reserved=()):
    """Generate paired analyses. A null panel keeps every unambiguous bundle."""
    used = set(roots).union(reserved)
    inventory, attempts, records, exclusions = [], [], [], []
    for i, (root, token) in enumerate(zip(roots, config["tokens"], strict=True), pair_offset + 1):
        pair_id = f"pilot-{i:03}"
        nonce, nonce_forms = choose_nonce(root, pair_id, config["seed"], indexes, used, attempts)
        used.add(nonce)
        inventory.append({
            "pair_id": pair_id, "source_id": "ud-tr-gb", "sentence_id": token[0],
            "token_id": token[1], "lemma": root, "nonce": nonce, "stratum": stratum(root),
        })
        forms = {"real": paradigm(root), "nonce": nonce_forms}
        counts = {kind: Counter(f["surface"] for f in items.values())
                  for kind, items in forms.items()}
        for key in forms["real"]:
            surfaces = {kind: items[key]["surface"] for kind, items in forms.items()}
            ambiguous = any(counts[k][s] > 1 for k, s in surfaces.items())
            if ambiguous or (panel is not None and key not in panel):
                exclusions.append({
                    "pair_id": pair_id, "bundle": key, "surfaces": surfaces,
                    "reason": "ambiguous" if ambiguous else "outside-panel",
                })
                continue
            for kind, items in forms.items():
                form = items[key]
                root_id = f"{pair_id}-{kind}"
                # Opaque IDs avoid leaking the answer into independent annotation.
                identity = f"{config['version']}:{root_id}:{form['surface']}"
                example_id = "pilot-" + hashlib.sha256(identity.encode()).hexdigest()[:16]
                records.append({
                    **form, "schema_version": "0.1.0", "id": example_id,
                    "root_id": root_id, "root": form["segments"][0], "root_type": kind,
                    "pair_id": pair_id, "split": "unassigned", "reviewers": [],
                    "validation_status": "pending",
                    "screening_status": "pending" if kind == "nonce" else "not_applicable",
                    "source_id": "pilot-nonce-v1" if kind == "nonce" else "ud-tr-gb",
                    "notes": "Pilot only. See manifest.json, inventory.jsonl and screening.jsonl.",
                })
    return inventory, attempts, records, exclusions


def review_template(records):
    """Blank first pass. Reviewers work from separate copies before seeing the key."""
    return [{
        "example_id": r["id"], "pair_id": r["pair_id"], "surface": r["surface"],
        "reviewer_id": None, "timestamp_utc": None, "segments": [], "morphemes": [],
        "features": dict.fromkeys(LABELS), "decision": None, "reason": "",
        "evidence_ref": "manifest.json",
    } for r in sorted(records, key=lambda r: r["id"])]


def support(records):
    result = {}
    for kind in ("real", "nonce"):
        group = [r for r in records if r["root_type"] == kind]
        counts = {}
        for target, labels in LABELS.items():
            values = Counter(r["features"][target] for r in group)
            counts[target] = {value: values[value] for value in labels}
        possessors = Counter(m for r in group for m in r["morphemes"] if m.startswith("POSS_"))
        counts["possessor_bundles"] = {p: possessors["POSS_" + p] for p in POSSESSORS if p}
        result[kind] = counts
    return result


def build(config_path: Path, registry_path: Path, corpus: Path, dictionary: Path, output: Path):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    sources = {s["source_id"]: s for s in registry["sources"]}
    indexes = {name: build_index(sources[name], path)
               for name, path in (("ud-tr-gb", corpus), ("zemberek-master", dictionary))}
    roots = read_roots(corpus, config["tokens"])
    inventory, attempts, records, exclusions = generate(config, roots, indexes)
    # The shared screen runs staging validation and independently checks retained queries.
    evidence = list(screen(records, registry, corpus, dictionary))
    expected = 2 * (len(roots) + sum(r["root_type"] == "nonce" for r in records))
    keys = {(e["root_id"], e["example_id"], e["source_id"]) for e in evidence}
    if len(keys) != expected or len(evidence) != expected or any(e["hits"] for e in evidence):
        raise ValueError("Incomplete or positive screen")
    if len({r["stratum"] for r in inventory}) != 12:
        raise ValueError("Pilot must cover all 12 harmony and ending strata")

    files = {
        "inventory": inventory, "attempts": attempts, "candidates": records,
        "exclusions": exclusions, "screening": evidence, "review-template": review_template(records),
    }
    output.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, rows in files.items():
        path = output / f"{name}.jsonl"
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                print(json.dumps(row, ensure_ascii=False), file=stream)
        hashes[path.name] = sha256(path)
    manifest = {
        "version": config["version"], "seed": config["seed"], "stage": "pilot-pending",
        "created_utc": datetime.now(timezone.utc).isoformat(), "git": git_state(config_path.parent),
        "config_sha256": sha256(config_path), "registry_sha256": sha256(registry_path),
        "file_sha256": hashes, "rows": {k: len(v) for k, v in files.items()},
        "exclude_from_main_test": sorted(set(roots) | {a["nonce"] for a in attempts}),
        "excluded_pair_bundles": Counter(row["reason"] for row in exclusions),
        "support": support(records),
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New local directory under data/processed/")
    args = parser.parse_args()
    summary = build(Path("configs/pilot_roots.json"), Path("data/source_registry.json"),
                    Path("data/raw/tr_gb-ud-test.conllu"), Path("data/raw/master-dictionary.dict"),
                    args.output)
    print(json.dumps(summary["rows"]))
