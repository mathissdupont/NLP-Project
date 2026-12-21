"""Regenerate the D014 paper tables and the public aggregate supplements."""
from collections import defaultdict
from statistics import mean
from pathlib import Path
import csv
import json
import sys
from hashlib import sha256

run = Path(sys.argv[1])
paper = Path(__file__).parent
analysis = run/"analysis"
diag = run/"diagnostics"
def read(path):
    return json.loads(path.read_text(encoding="utf8"))

for folder, name in [(analysis, "audit.json"), (diag, "completed.json")]:
    report = read(folder/name)
    if run.name != report["run_id"] or any(sha256((folder/p).read_bytes()).hexdigest() != digest
                                           for p,digest in report["files"].items()):
        raise ValueError("Invalid analysis or diagnostic files")
audit = read(analysis/"audit.json")
targets = {"Number":"Noun number", "Case":"Case", "Possession":"Possession",
           "Person[psor]":"Possessor person", "Number[psor]":"Possessor number"}
models = {"majority":"Majority", "char_ngram":"Character", "berturk":"BERTurk",
          "mbert":"mBERT", "xlmr":"XLM-R"}
enc = list(models)[2:]
selected = {(v['feature'],v['model']):v for v in audit['results']}
table = []
for ft,label in targets.items():
    for m,title in models.items():
        x = selected[ft,m]
        fields = [label if m=="majority" else "",title,str(x["layer"] if x["layer"] is not None else "--")]
        fields += [f"{x[k]:.3f}" for k in ("test_real","test_nonce","gap")]
        fields += [f'[{x["low"]:.3f}, {x["high"]:.3f}]']
        table.append(' & '.join(fields)+r' \\')
    table.append(r'\addlinespace[3pt]')
(paper/"primary-table.tex").write_text('\n'.join(table)+'\n',encoding='utf8',newline='\n')

def export(name, rows):
    with (analysis/name).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

controls = read(diag/"controls.json")
comp = read(diag/"composition.json")
def extract(rows):
    return [dict(model=r["model"],feature=r["feature"],seed=r["seed"],fit=r["n_fit"],
                 n=r["groups"]["test_real"]["n"],
                 **{k:v["macro_f1"] for k,v in r["groups"].items()}) for r in rows]
export("controls.csv",extract(controls))
export("composition.csv",extract(comp))
export("overlap.csv",[{k:v for k,v in r.items() if k not in ("fit_ids","assigned","prediction")}
                      for r in read(diag/"type-overlap.json")])
def f1(row):
    return row["groups"]["test_nonce"]["macro_f1"]
def best(rows):
    return max(rows,key=lambda r:r["groups"]["dev_real"]["macro_f1"])

for name in ["case-controls","composition"]:
    lines=[]
    if name=="case-controls":
        for m in enc:
            vals={r["model"].split("/")[1]:f1(r) for r in controls
                  if r["feature"]=="Case" and r["model"].startswith(m+"/")}
            lines.append(" & ".join([models[m]]+[f"{vals[k]:.3f}" for k in
                         ("lengths","random12","first12","mean12","last12")])+r" \\")
    else:
        for ft in targets:
            vals=[f1(best([r for r in comp if r["feature"]==ft and r["model"].split("/")[0]==m]))
                  for m in models]
            lines.append(" & ".join([targets[ft]]+[f"{v:.3f}" for v in vals])+r" \\")
    (paper/(name+".tex")).write_text('\n'.join(lines)+'\n',encoding="utf8",newline="\n")
