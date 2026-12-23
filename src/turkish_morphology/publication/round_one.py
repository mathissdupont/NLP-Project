"""Reconcile the frozen short-form exports without attributing extra decisions."""
from collections import Counter
from html import escape
from pathlib import Path
import json

from ..data.validation import load_jsonl
from ..experiments import sha256
from .quick import POOL, PLAN, TEAM, evaluate, verified

LOCAL = POOL / "short-review-v1"
CATEGORIES = ("Başka bir hâl okuması mümkün", "Yapay kök gerçek sözcük veya isim gibi",
              "Yapay kökün okunması zor")


def reconcile():
    plan = verified(PLAN)
    paths = [LOCAL / f"D015-Kisa-{s}.jsonl" for s in TEAM]
    logs = [load_jsonl(p) for p in paths]
    if any(not log or any(v["slot"] != s or v["checked"] is not True for v in log)
           for log, s in zip(logs, TEAM)):
        raise ValueError("Unexpected reviewer or incomplete response")
    result = evaluate(plan, logs)
    result["files"] = [sha256(p) for p in paths]
    if result != json.loads((LOCAL / "ilk-tur.json").read_text(encoding="utf8")):
        raise ValueError("First-pass inputs differ from the saved comparison")
    if any(result["missing_by_reviewer"].values()):
        raise ValueError("Complete first round required")
    return plan, logs, result


def summarize(plan, logs, result):
    counts = Counter(result["outcomes"].values())
    reasons = Counter()
    for log in logs:
        for a in log:
            if a["decision"] == "reject":
                reason = a["reason"].split(" · ")[1:2]
                reasons[reason[0] if reason and reason[0] in CATEGORIES else "Diğer"] += 1
    agreement = result["agreement"].values()
    return dict(scope="Cards only. No inferred human judgments.", plan=result["digest"],
                cards=len(plan["cards"]), decisions=sum(map(len, logs)),
                counts=result["counts"], totals=counts,
                exact_agreement=sum(s["raw"]*s["n"] for s in agreement)/len(plan["cards"]),
                pairwise_kappa_sorted=sorted(s["kappa"] for s in agreement if s["kappa"] is not None),
                reviewed_forms=2*result["selected_rows"], automatic_only=result["automatic_only_forms"],
                disputed_forms=2*sum(len(plan["cards"][p]["rows"]) for p in result["follow_up"]),
                sample_alert=result["sample_alert"], rejection_reasons=reasons)


def private_page(plan, logs, result):
    summary = summarize(plan, logs, result)
    counts = summary["totals"]
    rows = []
    for pid in result["follow_up"]:
        card = plan["cards"][pid]
        sample = not card["rows"][0]["flags"]
        context = "Rastgele kontrol" if sample else "Ön tarama"
        examples = "<br>".join(f'{r["row"]}. {escape(r["real"])} / {escape(r["fake"])} · {escape(r["case"])}'
                                for r in card["rows"])
        remarks = "<br>".join(escape(a["reason"]) for log in logs for a in log
                              if a["pair_id"]==pid and a["decision"]!="accept")
        rows.append((not sample, pid, f'<tr><td>{context}<br>{escape(pid)}</td>'
                     f'<td><b>{escape(card["real"])} / {escape(card["nonce"])}</b><br>{examples}</td>'
                     f'<td>{remarks}</td></tr>'))
    body = "".join(x[2] for x in sorted(rows))
    return f"""<!doctype html><html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kısa inceleme · İlk tur</title><style>
body{{margin:4% auto;max-width:1060px;padding:0 2%;font:16px/1.5 system-ui;color:#143930}}
table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;padding:12px;vertical-align:top}}
th{{background:#155d4f;color:white}}tr:nth-child(even){{background:#f4f6f3}}
div{{overflow:auto}}tr{{break-inside:avoid}}p{{max-width:78ch}}
@media print{{body{{font-size:10pt}}th{{color:black}}div{{overflow:visible}}}}</style>
<h1>Kısa inceleme · İlk tur</h1>
<p><b>{summary["decisions"]} karar · {summary["cards"]} kart · {counts["accepted"]} ortak kabul ·
{counts["unresolved"]} görüş ayrılığı</b></p>
<p>Her kartı iki kişi inceledi. Aşağıdaki her kartta bir kabul ve bir ret var.
İlk üç kart rastgele kontrolden geldi. Gerekçeler ilk oylardaki ifadeleri koruyor.</p>
<p>İnsan kontrolü {summary["reviewed_forms"]} biçimi kapsıyor. Kalan {summary["automatic_only"]}
biçim yalnız otomatik taramadan geçti. Görüş ayrılığı tek başına hatayı kanıtlamaz.</p>
<div><table><thead><tr><th>Kaynak</th><th>Gerçek / yapay · gösterilen satırlar</th>
<th>Ret gerekçesi</th></tr></thead><tbody>{body}</tbody></table></div></html>"""


if __name__ == "__main__":
    inputs = reconcile()
    print(json.dumps(summarize(*inputs), ensure_ascii=False, indent=2))
    with (LOCAL / "ilk-tur.html").open("x", encoding="utf8") as f:
        f.write(private_page(*inputs))
