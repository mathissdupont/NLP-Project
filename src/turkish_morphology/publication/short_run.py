"""Exploratory D015 analysis, with short-card decisions kept separate from labels."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from ..config import load_config, require_pinned_models
from ..data.nominal import CASES
from ..data.validation import load_jsonl
from ..experiments import sha256
from ..representations.alignment import align_word
from .audit import summary
from .inventory import CONFIG, POOL, read
from .review import allocate, material
from .round_one import reconcile, summarize

STACK = Path("configs/expanded.toml")
LAYERS = {"berturk":2, "mbert":5, "xlmr":1}
FIXED = {"berturk":.01, "mbert":1., "xlmr":1., "char":1., "char10":10., "end2":1., "end4":1.}


def write(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        print(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2), file=stream)


def split_pairs(pairs, report, cfg):
    if (any(report["missing_by_reviewer"].values()) or
            any(x not in ("accepted","unresolved","rejected") for x in report["outcomes"].values())
            or not report["outcomes"].keys() <= pairs.keys()):
        raise ValueError("Incomplete review")
    held = {k for k,v in report["outcomes"].items() if v != "accepted"}
    eligible = {p:x for p,x in pairs.items() if p not in held}
    groups = allocate(eligible, cfg)
    roles = {p:s for s, ids in groups.items() for p in ids}
    if len(roles)!=240 or roles.keys() & held:
        raise ValueError("Invalid family split")
    return groups, sorted(held), sorted(eligible.keys()-roles.keys())


def inputs():
    audit = summary()
    plan, logs, result = reconcile()
    _, pairs, _ = material()
    cfg = read(CONFIG)
    stack = load_config(STACK)
    require_pinned_models(stack)
    groups, held, unused = split_pairs(pairs, result, cfg)
    roles = {p:s for s, ids in groups.items() for p in ids}
    evidence = {x["id"]: x["panel"] for x in load_jsonl(POOL/"screening.jsonl")}
    data = load_jsonl(POOL/"candidates.jsonl")
    panels = {(x["pair_id"], tuple(x["morphemes"])):evidence[x["id"]]
              for x in data if x["root_type"]=="nonce"}
    rows = [dict(r, split=roles[r["pair_id"]], panel=panels[r["pair_id"],tuple(r["morphemes"])])
            for r in data if r["pair_id"] in roles]
    with (POOL/"covariates.csv").open(encoding="utf8",newline="") as f:
        cov = {r["id"]:r for r in csv.DictReader(f)}
    reviewed = {i for p in plan["cards"] for pair in result["reviewed_scope"][p] for i in pair}
    counts = Counter((r["pair_id"],r["root_type"],r["features"]["Case"],r["panel"]) for r in rows)
    if (len(rows)!=14400 or any(counts[p,side,c,k]!=n for p in roles for side in ("real","nonce")
                                  for c in CASES for k,n in (("A",2),("B",2),("N",1)))):
        raise ValueError("Wrong support")
    if any(cov[r["id"]]["pair"] != r["pair_id"] or cov[r["id"]]["case"] != r["features"]["Case"]
           for r in rows):
        raise ValueError("Covariate mismatch")
    meta = dict(scope="Exploratory, short review. No promotion of unreviewed labels.",
                release=False, inventory=audit["manifest"]["files"]["candidates.jsonl"],
                review=summarize(plan, logs, result), source_hashes=result["files"], roles=groups,
                excluded=held, reserve=unused, selected_audited_forms=sum(r["id"] in reviewed for r in rows),
                selected_audited_pairs=len(roles.keys() & plan["cards"].keys()),
                layers=LAYERS, cross_C=FIXED, seed=cfg["seed"], config=sha256(CONFIG), stack=sha256(STACK),
                solver=cfg["solver_seed"], row_ids=[r["id"] for r in rows])
    return rows, cov, meta, stack


def extract(path, model_name):
    import numpy as np
    import torch
    from transformers import AutoModel, AutoTokenizer
    rows, cov, meta, stack = inputs()
    if meta != read(path/"split.json"):
        raise ValueError("Split changed")
    spec = next(m for m in stack["models"] if m["name"] == model_name and m["enabled"])
    kwargs = dict(revision=spec["revision"], local_files_only=True)
    tokenizer = AutoTokenizer.from_pretrained(spec["checkpoint"], use_fast=True, **kwargs)
    model = AutoModel.from_pretrained(spec["checkpoint"], use_safetensors=True, **kwargs)
    model.requires_grad_(False)
    model.eval()
    if not tokenizer.is_fast or tokenizer.padding_side!="right":
        raise ValueError("Fast right-padded tokenizer required")
    layer = LAYERS[model_name]
    matrix = np.empty((len(rows),2,768), dtype=np.float32)
    order = sorted(range(len(rows)), key=lambda i:int(cov[rows[i]["id"]][model_name]))
    batch = 96
    with torch.inference_mode():
        for start in range(0,len(order),batch):
            idx = order[start:start+batch]
            words = [rows[i]["surface"] for i in idx]
            encoded = tokenizer(words, return_offsets_mapping=True, return_special_tokens_mask=True,
                                padding=True, truncation=False)
            mask = torch.zeros((len(idx), len(encoded["input_ids"][0])), dtype=torch.bool)
            for j,i in enumerate(idx):
                tokens = align_word(words[j],{k:v[j] for k,v in encoded.items()},
                                    unknown_id=tokenizer.unk_token_id,max_length=64)
                if len(tokens) != int(cov[rows[i]["id"]][model_name]):
                    raise ValueError("Changed tokenization")
                mask[j,tokens]=True
            model_input = {k:torch.tensor(v) for k,v in encoded.items() if k in tokenizer.model_input_names}
            if start==0:
                reference = model(**model_input,output_hidden_states=True).hidden_states[layer]
                # Only layers up to the selected hidden state enter either pooling rule.
                model.encoder.layer = model.encoder.layer[:layer]
            hidden = model(**model_input).last_hidden_state
            if start==0:
                torch.testing.assert_close(hidden, reference, rtol=1e-5, atol=1e-6)
            mean = (hidden*mask[:,:,None]).sum(dim=1)/mask.sum(dim=1,keepdim=True)
            last_index = (torch.arange(hidden.shape[1])[None,:]*mask).amax(dim=1)
            matrix[idx,0] = mean.numpy()
            matrix[idx,1] = hidden[torch.arange(len(idx)),last_index].numpy()
            if start%2400==0:
                print(model_name,start,flush=True)
    if not np.isfinite(matrix).all():
        raise ValueError("Non-finite vectors")
    f = path/(model_name+".npy")
    with f.open("xb") as stream:
        np.save(stream,matrix,allow_pickle=False)
    write(path/(model_name+".json"),dict(split=sha256(path/"split.json"), model=spec,
          layer=layer, pooling=["mean","last"], vectors=sha256(f), implementation=sha256(Path(__file__))))
    print("Completed",model_name,flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("path",type=Path)
    cli.add_argument("action",choices=["prepare","all",*LAYERS])
    args=cli.parse_args()
    if args.action=="prepare":
        rows, _, meta, _ = inputs()
        args.path.mkdir(exist_ok=False, parents=True)
        write(args.path/"split.json",meta)
        print(len(rows),meta["selected_audited_pairs"],meta["selected_audited_forms"])
    else:
        for m in (LAYERS if args.action=="all" else [args.action]):
            extract(args.path,m)
