"""Additional descriptive transfer check on common aligned BOUN dev tokens."""
import json
from functools import partial

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

from diagnostic import RUN, CASES, natural, f1, inputs, labels, read, select_classifier, sha256, tail, words
from turkish_morphology.publication.short_run import LAYERS
from turkish_morphology.representations.alignment import AlignmentError, align_word


def represent(spec, texts):
    args = dict(revision=spec["revision"], local_files_only=True)
    tok = AutoTokenizer.from_pretrained(spec["checkpoint"], use_fast=True, **args)
    enc = AutoModel.from_pretrained(spec["checkpoint"], use_safetensors=True, **args).eval()
    if not tok.is_fast or tok.padding_side != "right":
        raise ValueError("Incompatible tokenizer")
    vectors = {}
    layer = LAYERS[spec["name"]]
    with torch.inference_mode():
        for start in range(0, len(texts), 64):
            xs = texts[start:start + 64]
            batch = tok(xs, padding=False, truncation=False, return_offsets_mapping=True,
                        return_special_tokens_mask=True)
            accepted, positions, inputs = [], [], []
            for j, word in enumerate(xs):
                try:
                    idx = align_word(word, {k: v[j] for k, v in batch.items()},
                                     unknown_id=tok.unk_token_id, max_length=64)
                except AlignmentError:
                    continue
                accepted.append(word)
                positions.append(idx)
                inputs.append({k: batch[k][j] for k in tok.model_input_names if k in batch})
            if not accepted:
                continue
            padded = tok.pad(inputs, padding=True, return_tensors="pt")
            hidden = enc(**padded, output_hidden_states=True).hidden_states[layer]
            for j, (word, idx) in enumerate(zip(accepted, positions, strict=True)):
                vectors[word] = (hidden[j, idx].mean(0).numpy().copy(), hidden[j, idx[-1]].numpy().copy())
    return vectors


def evaluate(source):
    rows, _, meta, stack = inputs()
    if meta != read(RUN / "split.json"):
        raise ValueError("Changed split")
    train, dev, test = [[i for i, r in enumerate(rows)
                         if r["split"] == split and r["root_type"] == "real"]
                        for split in ("train", "dev", "test")]
    alpha = [r for r in source if r["surface"].isalpha()]
    texts = sorted(set(words(alpha)), key=lambda x: (len(x), x))
    matrices = {}
    encoded = {}
    for spec in stack["models"]:
        name = spec["name"]
        info = read(RUN / (name + ".json"))
        cache = RUN / (name + ".npy")
        if (info["split"] != sha256(RUN / "split.json") or info["model"] != spec
                or info["layer"] != LAYERS[name] or info["pooling"] != ["mean", "last"]
                or info["vectors"] != sha256(cache)):
            raise ValueError("Unexpected D015 cache")
        matrices[name] = np.load(cache, mmap_mode="r", allow_pickle=False)
        encoded[name] = represent(spec, texts)
    target = [r for r in alpha if all(r["surface"] in d for d in encoded.values())]
    known = {rows[i]["root"] for i in train + dev}
    unseen = [i for i, r in enumerate(target) if r["root"] not in known]
    predictions = {}
    params = {}
    for name in ["end2", "end4", "char", *LAYERS, *(s + "_last" for s in LAYERS)]:
        model = name.split("_")[0]
        char = model not in LAYERS
        pool = int(name.endswith("_last"))

        def x(ids):
            if char:
                return words([rows[i] for i in ids])
            return matrices[model][ids, pool, :]

        def y(ids):
            return labels([rows[i] for i in ids])

        clf, sel = select_classifier(
            x(train), y(train), x(dev), y(dev), CASES, stack["probe"], meta["solver"],
            character=char, character_analyzer=partial(tail, width=int(name[-1])) if name.startswith("end") else "char")
        if sel["selected_c"] != read(RUN / (name + "-metrics.json"))["selection"]["selected_c"]:
            raise ValueError("Unexpected validation selection")
        expected = read(RUN / (name + "-pred.json"))["primary"]
        if clf.predict(x(test)).tolist() != [expected[rows[i]["id"]] for i in test]:
            raise ValueError("Unexpected D015 predictions")
        data = words(target) if char else np.stack([encoded[model][w][pool] for w in words(target)])
        pred = clf.predict(data)
        predictions[name] = pred
        params[name] = sel["selected_c"]
    return target, unseen, predictions, params


def main():
    source = list(natural())
    target, unseen, predictions, params = evaluate(source)
    output = dict(total=len(source), alphabetic=sum(r["surface"].isalpha() for r in source),
                  aligned=len(target), novel_lemma=len(unseen))
    for name, pred in predictions.items():
        output[name] = dict(c=params[name], macro_f1=f1(target, pred),
                            novel_lemma_f1=f1([target[i] for i in unseen], pred[unseen]))
    return output


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, allow_nan=False))
