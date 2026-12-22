"""Audit tokenizer coverage without loading model weights or fitting any classifier."""
from collections import Counter, defaultdict
import csv
from importlib.metadata import version
import json
from pathlib import Path
from statistics import mean

from ..config import load_config, require_pinned_models
from ..data.validation import load_jsonl
from ..experiments import sha256
from ..representations.alignment import align_word, AlignmentError
from .inventory import CONFIG, POOL, read


def checked(pool=POOL):
    manifest = read(pool/"manifest.json")
    if manifest["release"] or sha256(CONFIG)!=manifest["config_sha256"]:
        raise ValueError("Expected a pending, version-matched inventory")
    for file, digest in manifest["files"].items():
        if sha256(pool/file) != digest:
            raise ValueError(f"Changed {file}")
    return manifest


def run(pool=POOL):
    from transformers import AutoTokenizer
    audit = checked(pool)
    inventory = {p["pair_id"]:p for p in load_jsonl(pool/"inventory.jsonl")}
    records = load_jsonl(pool/"candidates.jsonl")
    config = load_config(Path("configs/expanded.toml"))
    require_pinned_models(config)
    items = {}
    for r in records:
        p = inventory[r["pair_id"]]
        items[r["id"]] = dict(id=r["id"], pair=p["pair_id"], kind=r["root_type"],
            case=r["features"]["Case"], suffix_count=len(r["morphemes"]),
            letters=len(r["surface"]), root_length=len(r["root"]), harmony=p["stratum"],
            real_lemma_noun_count=p["count"], band=p["frequency_band"])
    stats, failed = [], set()
    for spec in config["models"]:
        model = spec["name"]
        tok = AutoTokenizer.from_pretrained(spec["checkpoint"], revision=spec["revision"],
                                           use_fast=True, local_files_only=True)
        if not tok.is_fast:
            raise ValueError("Fast tokenizer required")
        groups = defaultdict(list)
        boundaries = Counter()
        for start in range(0, len(records), 256):
            chunk = records[start:start+256]
            batch = tok([r["surface"] for r in chunk], return_offsets_mapping=True,
                        return_special_tokens_mask=True, truncation=False)
            for j,r in enumerate(chunk):
                enc = {k:v[j] for k,v in batch.items()}
                target = items[r["id"]]
                try:
                    pos = align_word(r["surface"], enc, unknown_id=tok.unk_token_id, max_length=64)
                except AlignmentError as ex:
                    failed.add(r["pair_id"])
                    target[model] = str(ex)
                    target[model+"_crosses"] = None
                    continue
                cross = any(enc["offset_mapping"][i][0] < len(r["root"]) <
                            enc["offset_mapping"][i][1] for i in pos)
                target[model] = len(pos)
                target[model+"_crosses"] = int(cross)
                groups[r["root_type"]].append(len(pos))
                boundaries[r["root_type"]] += cross
        for side,counts in groups.items():
            stats.append(dict(model=model, side=side, n=len(counts), mean=mean(counts),
                              max=max(counts), root_boundary_crossings=boundaries[side],
                              revision=spec["revision"]))
    table = pool/"covariates.csv"
    with table.open("x", encoding="utf-8", newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(next(iter(items.values()))))
        writer.writeheader()
        writer.writerows(items.values())
    info=dict(scores_produced=False, inventory=audit["files"]["candidates.jsonl"],
              transformers=version("transformers"), tokenizers=version("tokenizers"),
              stats=stats, failed_families=sorted(failed),
              chain_counts=Counter(x["suffix_count"] for x in items.values()), csv_sha256=sha256(table))
    (pool/"tokenizers.json").write_text(json.dumps(info, indent=2),encoding="utf8")
    print(stats, len(failed))


if __name__ == "__main__":
    run()
