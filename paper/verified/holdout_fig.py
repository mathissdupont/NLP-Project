"""Render test table and error bars from public aggregates."""
import json
from pathlib import Path
import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor

here = Path(__file__).resolve().parent
fig = here / "fig"
data = json.loads((here.parents[1]/"reports/D016/results.json").read_bytes())
scores = data["test"]["scores"]
names = dict(char="All positions 1--4", end2="End 1--2", end4="End 1--4",
             berturk="BERTurk mean", berturk_last="BERTurk last",
             mbert="mBERT mean", mbert_last="mBERT last",
             xlmr="XLM-R mean", xlmr_last="XLM-R last")
with (fig/"test.tex").open("w", encoding="utf8", newline="\n") as out:
    for k, name in names.items():
        values = [scores[s][k]["macro_f1"] for s in ("common", "novel_lemma", "novel_form")]
        values.append(scores["balanced"][k]["accuracy"])
        print(" & ".join([name, *(f"{v:.3f}".lstrip("0") for v in values)])+r" \\", file=out)

pdfmetrics.registerFont(TTFont("Vera", str(Path(reportlab.__file__).parent/"fonts/Vera.ttf")))
c = Canvas(str(fig/"paired.pdf"), pagesize=(250,125), invariant=1, initialFontName="Vera")
ink, edge, dark, grid = map(HexColor, ("#192A40","#AE431F","#006E80","#D2DEE5"))
c.setFont("Vera", 7)
def x(v):
    return 95+v*9.7
for t in (0, 3, 6, 9, 12):
    c.setStrokeColor(ink if not t else grid)
    c.setLineWidth(.65)
    c.line(x(t), 3, x(t), 111)
    c.setFillColor(ink)
    c.drawCentredString(x(t), 116, str(t))
for i,k in enumerate(["end2","berturk","berturk_last","mbert","mbert_last","xlmr","xlmr_last"]):
    z = data["paired"][k]
    y = 103 - i*15.5
    low, high = (x(100*v) for v in z["percentiles"])
    c.setFillColor(ink)
    c.drawString(1, y-2.4, names[k].replace("--","–"))
    c.drawRightString(249, y-2.4, f"{100*z['gap']:+.2f}")
    col = edge if k=="end2" else dark
    c.setStrokeColor(col)
    c.setFillColor(col)
    c.setLineWidth(1.15)
    c.line(low,y,high,y)
    for bound in (low,high):
        c.line(bound,y-2.3,bound,y+2.3)
    c.circle(x(100*z["gap"]), y, 2.4, stroke=0, fill=1)
c.save()
