"""Regenerate the balanced comparison table and figures from aggregate metrics."""
from pathlib import Path
import json
import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor

here = Path(__file__).resolve().parent
out = here/"fig"
out.mkdir(exist_ok=True)
data = json.loads((here.parents[1]/"reports/D015/exploratory.json").read_text(encoding="utf8"))
metrics = data["metrics"]
for name in ("Vera", "VeraBd"):
    pdfmetrics.registerFont(TTFont(name, str(Path(reportlab.__file__).parent/"fonts"/(name+".ttf"))))

ink, blue, red, grey, light = [HexColor(x) for x in ("#192A40","#006E80","#B94418","#52657B","#DCE6EA")]
names = {"char":"All 1--4","end2":"End 1--2","end4":"End 1--4",
         "berturk":"BERTurk","mbert":"mBERT","xlmr":"XLM-R"}
with (out/"balanced.tex").open("w",encoding="utf8",newline="\n") as f:
    for name,display in names.items():
        for variant in (["","_last"] if name in data["layers"] else [""]):
            item=metrics[name+variant]
            real,nonce=[item["primary"][s]["macro_f1"] for s in ("real","nonce")]
            pool=("Last" if variant else "Mean") if name in data["layers"] else "---"
            line=f"{display} & {pool} & {real:.3f} & {nonce:.3f} & "+"$"+f"{item['gap']['gap']*100:+.2f}"+"$"
            print(line+r" \\",file=f)


def text(x,y,t,col=ink,right=False,bold=False,size=7):
    c.setFont("VeraBd" if bold else "Vera",size)
    c.setFillColor(col)
    (c.drawRightString if right else c.drawString)(x,y,t)


def bar(x,y,w,col):
    c.setFillColor(col)
    c.rect(x,y,w,6,fill=1,stroke=0)


c=Canvas(str(out/"chain.pdf"),pagesize=(254,131),invariant=1,initialFontName="Vera")
text(1,121,"Suffixes (n)",bold=True)
text(83,121,"Real",blue,bold=True)
text(134,121,"Nonce",red,bold=True)
text(252,121,"Error rate",grey,True)
for j in range(4):
    y=99-26*j
    for i,side in enumerate(("real","nonce")):
        v=next(r for r in metrics["berturk"]["slices"] if r["side"]==side and
               r["field"]=="suffix_count" and r["value"]==str(j))
        pct=v["errors"]/v["n"]*100
        color=(blue,red)[i]
        bar(65,y-9*i,pct*4,color)
        text(69+pct*4,y-9*i,f"{pct:.1f}%",color)
    text(1,y-5,f'{j} ({v["n"]:,})')
c.save()

c=Canvas(str(out/"crossed.pdf"),pagesize=(254,155),invariant=1,initialFontName="Vera")
text(1,144,"Classifier",bold=True)
text(182,144,"Seen",blue,True,True)
text(251,144,"Withheld",red,True,True)
for i,(m,display) in enumerate([("berturk","BERTurk"),("mbert","mBERT"),("xlmr","XLM-R"),
                                ("char","All 1–4, C=1"),("char10","All 1–4, C=10"),("end2","End 1–2"),("end4","End 1–4")]):
    y=125-18*i
    text(1,y,display)
    for j,k in enumerate(("seen","held")):
        val=metrics[m]["cross"][k]["nonce"]["family_f1"]
        x=69+82*val
        c.setStrokeColor(light)
        c.line(69,y+6-j*7,151,y+6-j*7)
        col=(blue,red)[j]
        bar(69,y+3-j*7,x-69,col)
        text(182+69*j,y,f"{val:.3f}",col,True,True)
text(67,1,"0",grey)
text(147,1,"1",grey)
c.save()
