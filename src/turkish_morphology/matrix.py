"""Run a matched three-encoder comparison on a validated exploratory pilot."""
import argparse
from collections import defaultdict
import csv
from html import escape
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from .config import load_config, require_pinned_models
from .data.handoff import BASELINES, apply_exclusions, check_layer
from .experiments import prepare_run, sha256
from .representations.extraction import cache_identity, extract_cache, read_cache

CHECKPOINTS = {
    "berturk": "dbmdz/bert-base-turkish-cased",
    "mbert": "google-bert/bert-base-multilingual-cased",
    "xlmr": "FacebookAI/xlm-roberta-base",
}


def check_config(config):
    require_pinned_models(config)
    enabled = {m["name"]: m["checkpoint"] for m in config["models"] if m["enabled"]}
    if enabled != CHECKPOINTS or config["experiment"]["stage"] != "pilot":
        raise ValueError("Expected a pilot with all three base checkpoints enabled")
    if config["data"]["condition"] != "root_generalization":
        raise ValueError("Only audited root-generalization pilots are supported")


def common_inputs(records, original, caches):
    """Intersect eligibility BEFORE fitting, including for both baselines."""
    failures = defaultdict(list)
    eligible = set(original["cache_ids"])
    for model, (_, examples, _) in caches.items():
        for row in examples["excluded"]:
            if row["id"] in eligible:
                failures[row["id"]].append(f'{model}: {row["reason"]}')
    handoff = apply_exclusions(original, records, {k: ", ".join(v) for k, v in failures.items()})
    matrices = {}
    for model, (vectors, _, metadata) in caches.items():
        if vectors.shape[1:] != (13, 768):
            raise ValueError(f"Unexpected encoder shape for {model}")
        positions = {key: i for i, key in enumerate(metadata["ids"])}
        indices = [positions[key] for key in handoff["cache_ids"]]
        for layer in range(13):
            matrix = vectors[indices, layer, :]
            check_layer(handoff, [metadata["ids"][i] for i in indices], matrix, hidden_size=768)
            matrices[model, layer] = matrix
    return handoff, matrices


def summary(metrics, targets, seeds):
    """Average fixed-seed scores. Break development ties by lower layer."""
    grouped = defaultdict(dict)
    for row in metrics:
        key = row["feature"], row["model"], row["layer"]
        if row["seed"] in grouped[key]:
            raise ValueError("Duplicate seed in result")
        grouped[key][row["seed"]] = row["groups"]
    result = []
    for feature in targets:
        for model in (*BASELINES, *CHECKPOINTS):
            candidates = []
            for layer in ([None] if model in BASELINES else range(13)):
                rows = grouped[feature, model, layer]
                if set(rows) != set(seeds):
                    raise ValueError("Incomplete matrix")
                if any(group["macro_f1"] is None for row in rows.values() for group in row.values()):
                    raise ValueError("Missing class support after joint exclusions")
                dev = mean(row["dev_real"]["macro_f1"] for row in rows.values())
                candidates.append((dev, layer, rows))
            dev, layer, rows = max(candidates, key=lambda x: x[0])
            real, nonce = (mean(r[g]["macro_f1"] for r in rows.values())
                           for g in ("test_real", "test_nonce"))
            result.append(dict(feature=feature, model=model, layer=layer, dev_real=dev,
                               test_real=real, test_nonce=nonce, gap=real - nonce,
                               n_per_test_group=rows[seeds[0]]["test_real"]["n"]))
    return result


def render_report(rows, run_id, counts, excluded, pairs):
    """Self-contained local report. No private example or reviewer IDs."""
    names = {"berturk": "BERTurk", "mbert": "mBERT", "xlmr": "XLM-R",
             "char_ngram": "Karakter n-gram", "majority": "Çoğunluk"}
    targets = {"Number": "Adın sayısı", "Case": "Hâl", "Possession": "İyelik varlığı",
               "Person[psor]": "İyelik kişisi", "Number[psor]": "İyelik sayısı"}
    tables = []
    for feature in dict.fromkeys(row["feature"] for row in rows):
        table = [f'<h2>{targets[feature]}</h2><div><table><thead><tr><th>Yöntem</th>'
                 '<th>Katman</th><th>Grup başına</th><th>Gerçek</th><th>Uydurma</th>'
                 '<th>Fark</th></tr></thead><tbody>']
        for row in rows:
            if row["feature"] != feature:
                continue
            layer = "—" if row["layer"] is None else row["layer"]
            scores = "".join(f'<td>{row[k]:.3f}</td>'.replace(".", ",")
                             for k in ("test_real", "test_nonce", "gap"))
            table.append(f'<tr><th>{names[row["model"]]}</th><td>{layer}</td>'
                         f'<td>{row["n_per_test_group"]}</td>{scores}</tr>')
        tables.append("".join(table) + "</tbody></table></div>")
    return f"""<!doctype html><html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Türkçe ekler · Üç modelin karşılaştırması</title>
<style>
body{{margin:4vw auto;padding:0 5vw;max-width:900px;background:#f6f7f2;color:#15312e;font:16px/1.55 system-ui}}
h1{{font:600 clamp(2rem,5vw,3rem)/1.1 Georgia,serif}}h2{{margin:1.4em 0 .4em}}
aside{{background:#e3efe7;padding:1em;border-left:4px solid #136456}}
div{{overflow:auto}}table{{border-collapse:collapse;width:100%;white-space:nowrap;background:white}}
td,th{{font-variant-numeric:tabular-nums;text-align:right;border-bottom:1px solid #dae4df;padding:.6em}}
th:first-child{{text-align:left}}thead{{background:#164e45;color:white}}a{{color:#086552}}
tbody tr:nth-child(n+3){{background:#edfaf6}}small{{overflow-wrap:anywhere}}
</style><small>ÖN DENEME · {escape(run_id)}</small><h1>Türkçe ekleri okumak</h1>
<aside>{counts} sözcük içeren pilotta test bölümü {pairs} kök çifti içeriyor.
Ortak değerlendirmeden çıkarılan uygun kayıt sayısı {excluded}.
Bu pilot tek başına modellerin ezberlediğini veya kuralları öğrendiğini göstermez.</aside>
<p>Test puanları makro F1 cinsindendir. 1 tam başarıdır. Fark, yuvarlama öncesinde gerçek
puandan uydurma puan çıkarılarak hesaplanır. Her görevde katman seçimi gerçek geliştirme
puanlarının ortalamasına göre yapıldı. Eşitlikte en küçük katman numarası seçildi.
Katman 0 giriş gösterimidir. Tohumlar aynı veri bölmesini kullanır.</p>
<a href="comparison.csv" download>CSV indir</a> · <a href="scores/metrics.json">Tüm katmanlar</a>
{"".join(tables)}</html>"""


def execute(run, device, allow_download):
    from .probing.inputs import load_run, read_json
    from .probing.runner import score_plans, _save

    started = perf_counter()
    manifest, config, records, original = load_run(run)
    check_config(config)
    inputs = run / "config.toml", run / "dataset.jsonl", run / "sources.json"
    caches, hashes = {}, {}
    for model in CHECKPOINTS:
        print(f"Extracting {model}", flush=True)
        path = run / model
        identity = cache_identity(*inputs, model_name=model, device=device, staging=False)
        extract_cache(*inputs, path, model_name=model, device=device, allow_download=allow_download)
        caches[model] = read_cache(path, expected_identity=identity,
                                   expected_ids=[r["id"] for r in records])
        hashes[model] = sha256(path / "manifest.json")
    if load_run(run)[0] != manifest:
        raise ValueError("Prepared inputs changed during extraction")
    handoff, matrices = common_inputs(records, original, caches)
    del caches
    _save(run / "encoders.json", hashes)
    print(f"Scoring {len(handoff['cache_ids'])} shared IDs", flush=True)
    out = run / "scores"
    score_plans(run, out, manifest, config, records, handoff, matrices, perf_counter(),
                "three_encoder_pilot", sha256(run / "encoders.json"))
    evaluation = read_json(out / "evaluation.json")
    if evaluation["status"] != "scored":
        raise ValueError("Incomplete probe support. See scores/selection.json")
    exp = config["experiment"]
    rows = summary(read_json(out / "metrics.json"), exp["targets"], exp["seeds"])
    with (run / "comparison.csv").open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: str(v).replace(".", ",") if isinstance(v, float) else v
                             for k, v in row.items()})
    test_pairs = {row["pair_id"] for row in records if row["split"] == "test"}
    html = render_report(rows, run.name, len(records), len(handoff["exclusions"]), len(test_pairs))
    (run / "sonuclar.html").write_text(html, encoding="utf-8")
    _save(run / "comparison.json", {
        "status": "scored", "scope": "exploratory-pilot", "run_id": run.name,
        "selection": "max mean dev_real macro_f1 then lowest layer",
        "seeds": exp["seeds"], "excluded": len(handoff["exclusions"]),
        "elapsed_seconds": perf_counter() - started,
        "evaluation_sha256": sha256(out / "evaluation.json"),
        "html_sha256": sha256(run / "sonuclar.html"),
        "csv_sha256": sha256(run / "comparison.csv"), "results": rows,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/matrix.toml"))
    parser.add_argument("--dataset", type=Path)
    parser.add_argument("--sources", type=Path, default=Path("data/source_registry.json"))
    parser.add_argument("--output", type=Path, default=Path("results/runs/matrix"))
    parser.add_argument("--device", choices=["cpu", "cuda", "mps"], default="cpu")
    parser.add_argument("--allow-download", action="store_true")
    args = parser.parse_args()
    config = load_config(args.config)
    check_config(config)
    dataset = args.dataset or Path(config["data"]["dataset"])
    run = prepare_run(args.config, dataset, args.sources, args.output)
    print(run, flush=True)
    try:
        execute(run, args.device, args.allow_download)
    except Exception as error:
        (run / "FAILED.json").write_text(json.dumps({"error": type(error).__name__,
                                                      "message": str(error)}), encoding="utf-8")
        raise
    print(run / "sonuclar.html")


if __name__ == "__main__":
    main()
