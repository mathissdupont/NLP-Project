"""Rebuild and register a local extension without promoting or modifying any vote."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from ..experiments import sha256
from .augment import expand
from .review import compare
from .validation import load_jsonl


def register(pilot, logs, extension, output):
    if output.exists():
        raise FileExistsError(output)
    with TemporaryDirectory() as tmp:
        replay = Path(tmp) / "replay"
        rebuilt = expand(pilot, logs, replay)
        manifest = json.loads((extension / "manifest.json").read_text(encoding="utf-8"))
        for field in ("version", "stage", "base_manifest_sha256", "review_sha256",
                      "extension_sha256", "registry_sha256", "rows", "file_sha256",
                      "original_review_counts", "held_families", "exclude_from_main_test"):
            if manifest[field] != rebuilt[field]:
                raise ValueError(f"Replay mismatch: {field}")
        for name, digest in rebuilt["file_sha256"].items():
            if sha256(extension / name) != digest:
                raise ValueError(f"Changed inventory file: {name}")
        rows = load_jsonl(replay / "combined.jsonl")
        if any(r["reviewers"] or r["validation_status"] != "pending" or
               r["split"] != "unassigned" for r in rows):
            raise ValueError("Expected unassigned, pending inventory only")
        generated = {r["id"]: r["origin"] for r in load_jsonl(replay / "lineage.jsonl")}
        held = {r["id"] for r in load_jsonl(replay / "held.jsonl")}
        original = pilot / "candidates.jsonl"
        decisions = compare(load_jsonl(original), sha256(original), *(load_jsonl(f) for f in logs))
        if [sha256(f) for f in logs] != rebuilt["review_sha256"]:
            raise ValueError("Reviews changed during registration")
        output.mkdir(parents=True)
        shutil.copyfile(replay / "combined.jsonl", output / "pool.jsonl")
        statuses = Counter()
        with (output / "inventory.csv").open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, delimiter=";")
            writer.writerow(["ID", "Kök çifti", "Tür", "Sözcük", "Çözümleme", "Kaynak", "Durum"])
            for r in rows:
                key = r["id"]
                if key in generated:
                    status = "held" if key in held else "pending"
                else:
                    status = decisions["outcomes"][key]
                statuses[status] += 1
                writer.writerow([key, r["pair_id"], r["root_type"], r["surface"],
                                 "-".join(r["segments"]), generated.get(key, "original"), status])
    summary = {
        "inventory": rebuilt["version"], "release": False,
        "records": len(rows), "unique_surfaces": len({r["surface"] for r in rows}),
        "pairs": len({r["pair_id"] for r in rows}),
        "root_types": Counter(r["root_type"] for r in rows), "status": statuses,
        "pool_sha256": sha256(output / "pool.jsonl"),
        "index_sha256": sha256(output / "inventory.csv"),
    }
    audit = dict(summary, registered_utc=datetime.now(timezone.utc).isoformat(),
                 source_manifest_sha256=sha256(extension / "manifest.json"),
                 lineage_sha256=rebuilt["file_sha256"]["lineage.jsonl"],
                 exclude_from_main_test=rebuilt["exclude_from_main_test"])
    (output / "manifest.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("logs", type=Path, nargs=3)
    parser.add_argument("--extension", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(register(**vars(parser.parse_args())), indent=2))
