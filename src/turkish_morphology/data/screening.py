"""Offline exact-match evidence for nonce review. Never approve or edit records."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from .validation import load_jsonl, turkish_lower, validate_records


def build_index(source: dict, path: Path) -> Counter:
    """Count one hit per token (even if FORM == LEMMA) or dictionary entry."""
    content = path.read_bytes()
    if source.get("approved_for_research") is not True:
        raise ValueError(f"{path}: research use not approved")
    if hashlib.sha256(content).hexdigest() != source["sha256"]:
        raise ValueError(f"{path}: SHA-256 mismatch")
    counts = Counter()
    for line in content.decode("utf-8-sig").splitlines():
        if not line.strip():
            continue
        if source["source_id"] == "ud-tr-gb":
            if line.startswith("#"):
                continue
            fields = line.split("\t")
            if fields[0].isdigit():
                counts.update({turkish_lower(value) for value in fields[1:3] if value != "_"})
        elif source["source_id"] == "zemberek-master":
            if not line.startswith("##"):
                counts[turkish_lower(line.split()[0])] += 1
        else:
            raise ValueError("Unsupported screening resource")
    if not counts:
        raise ValueError(f"{path}: no entries indexed")
    return counts


def screen(records: list[dict], registry: dict, corpus: Path, dictionary: Path):
    report = validate_records(records, sources=registry)
    if not report.valid:
        raise ValueError("\n".join(report.errors))
    sources = {entry["source_id"]: entry for entry in registry["sources"]}
    indexes = {}
    for key, path in (("ud-tr-gb", corpus), ("zemberek-master", dictionary)):
        indexes[key] = build_index(sources[key], path)

    seen_roots = set()
    for record in records:
        if record["root_type"] != "nonce":
            continue
        root_id = record["root_id"]
        for field in ("root", "surface"):
            if field == "root":
                if root_id in seen_roots:
                    continue
                seen_roots.add(root_id)
            query = turkish_lower(record[field])
            for key, counts in indexes.items():
                yield {
                    "method": "tr-exact-v1",
                    "pair_id": record["pair_id"],
                    "root_id": root_id,
                    "example_id": record["id"] if field == "surface" else None,
                    "field": field,
                    "query": query,
                    "source_id": key,
                    "version": sources[key]["version"],
                    "sha256": sources[key]["sha256"],
                    "hits": counts[query],
                }
    if not seen_roots:
        raise ValueError("No nonce candidates to screen")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("dictionary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sources", type=Path, default=Path("data/source_registry.json"))
    args = parser.parse_args()
    registry = json.loads(args.sources.read_text(encoding="utf-8"))
    try:
        rows = list(screen(load_jsonl(args.records), registry, args.corpus, args.dictionary))
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                print(json.dumps(row, ensure_ascii=False), file=stream)
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
