"""Build a private, unscored review packet for independent root families."""
from pathlib import Path
import json
from html import escape

from ..experiments import sha256
from .augment import check_pool
from .pilot import generate, read_roots, support
from .review import make_forms, review_evidence
from .screening import build_index
from .validation import load_jsonl, turkish_lower


def build(output):
    def read(path):
        return json.loads(path.read_text(encoding="utf8"))
    cfg = Path("configs/independent.json")
    config = read(cfg)
    corpus = Path("data/raw/tr_gb-ud-test.conllu")
    dictionary = Path("data/raw/master-dictionary.dict")
    sources = Path("data/source_registry.json")
    registry = read(sources)
    by_source = {s["source_id"]: s for s in registry["sources"]}
    indexes = {k: build_index(by_source[k], f) for k, f in (
        ("ud-tr-gb", corpus), ("zemberek-master", dictionary))}
    base = Path("data/splits/expanded-d014")
    pilot = read(base / "split.json")
    if sha256(base / "dataset.jsonl") != pilot["dataset_sha256"]:
        raise ValueError("Changed pilot inventory")
    reserved = {turkish_lower(r) for r in pilot["exclude_from_main_test"]}
    roots = read_roots(corpus, config["tokens"])
    inv, attempts, records, excluded = generate(config, roots, indexes, reserved=reserved, pair_offset=100)
    candidates = {turkish_lower(r["root"]) for r in records}
    if any(r.startswith(p) or p.startswith(r) for r in candidates for p in reserved):
        raise ValueError("Potential overlap with pilot family")
    forms = {turkish_lower(r["surface"]) for r in load_jsonl(base/"dataset.jsonl")}
    if any(turkish_lower(r["surface"]) in forms for r in records):
        raise ValueError("Surface overlap with pilot")
    for r in records:
        r["notes"] = "Independent candidate. Human review and derivational-family audit pending."
    checks = check_pool(records, registry, corpus, dictionary)
    output.mkdir(parents=True)
    files = {}
    for name, items in (("candidates", records), ("attempts", attempts), ("inventory", inv),
                        ("exclusions", excluded), ("screening", checks)):
        path = output/(name+".jsonl")
        with path.open("x", encoding="utf8", newline="\n") as f:
            for row in items:
                print(json.dumps(row, ensure_ascii=False), file=f)
        files[path.name] = sha256(path)
    manifest = dict(status="pending", release=False, records=len(records), pairs=len(inv),
                    pilot_split_sha256=sha256(base/"split.json"), registry_sha256=sha256(sources),
                    config_sha256=sha256(cfg), file_sha256=files, support=support(records),
                    root_and_prefix_matches=0, pilot_surface_matches=0, screening_checks=len(checks))
    (output/"manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    make_forms(records, files["candidates.jsonl"], output/"forms", 3,
               evidence=review_evidence(output, corpus))
    table = "".join(f"<tr><td>{r['pair_id']}</td><td>{escape(r['lemma'])}</td>"
                    f"<td>{escape(r['nonce'])}</td><td>{escape(r['stratum'])}</td>"
                    f"<td>{r['sentence_id']} / {r['token_id']}</td></tr>" for r in inv)
    links = " · ".join(f'<a href="forms/review-{s}.html">Form {s}</a>' for s in 'ABC')
    (output/"index.html").write_text(f"""<!doctype html><html lang="tr"><meta charset="utf-8">
<title>Bağımsız kök adayları</title><style>body{{max-width:860px;margin:4em auto;padding:1em;
font:17px/1.55 system-ui;color:#123e39}}table{{width:100%;text-align:left;border-collapse:collapse}}
td,th{{border-bottom:1px solid #ccd;padding:6px}}th{{background:#eef5f2}}</style>
<h1>{len(inv)} yeni kök çifti</h1><p>{len(records)} aday biçim henüz puanlanmadı.
İki kaynakta tam eşleşme ve pilotta kök, önek veya yüzey biçimi çakışması bulunmadı.
Türetim ilişkisini, özel adları, başka bir sözcük olarak okunabilen biçimleri ve ek uyumunu
ayrıca inceleyin. Her inceleyen farklı form kullanır. Kararsızsanız nedenini yazın.</p>
<p>{links}</p><table><tr><th>Çift</th><th>Gerçek</th><th>Uydurma</th><th>Grup</th>
<th>UD cümle / sözcük</th></tr>{table}</table></html>""", encoding="utf8")
    print(len(records), len(checks), [(r["lemma"], r["nonce"]) for r in inv])


if __name__ == "__main__":
    build(Path("data/processed/independent-v1"))
