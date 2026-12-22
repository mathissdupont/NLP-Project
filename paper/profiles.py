"""Render an aggregate layer profile page from the D014 audit with ReportLab."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean
import sys

from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

run = Path(sys.argv[1])
data = defaultdict(list)
with (run/"analysis/profiles.csv").open(encoding="utf-8-sig") as stream:
    for row in csv.DictReader(stream):
        if row["run_id"] != run.name:
            raise ValueError("Mismatched report")
        for side in ("test_real", "test_nonce"):
            data[row["feature"], row["model"], row["layer"], side].append(float(row[side]))
pdf = canvas.Canvas(str(run/"analysis/layers.pdf"), pagesize=(840, 780))
pdf.setTitle("Layer profiles | D014")
dark, green, clay = (HexColor(x) for x in ("#103631","#007164","#C34624"))


def text(x,y,s,size=10,color=dark):
    pdf.setFont("Helvetica",size)
    pdf.setFillColor(color)
    pdf.drawString(x,y,s)


text(32,728,"Which layers carry the signal?",26)
text(32,704,"Test macro-F1, mean over five seeds. All panels use a 0 to 1 scale.",12)
text(615,704,"Real roots",12,green)
text(700,704,"Nonce roots",12,clay)
for j,(model,title) in enumerate(zip(("berturk","mbert","xlmr"),("BERTurk","mBERT","XLM-R"))):
    x = 170 + 220*j
    text(x,662,title,15)
    for i,(ft,label) in enumerate(zip(("Number","Case","Possession","Person[psor]","Number[psor]"),
                                     ("Noun number","Case","Possession","Possessor person","Possessor number"))):
        y = 552 - i*118
        if j == 0:
            text(32,y+36,label,12)
        for tick in (0,.5,1):
            pdf.setStrokeColor(HexColor("#D7E4DE"))
            pdf.setLineWidth(.6)
            pdf.line(x,y+78*tick,x+180,y+78*tick)
            text(x-18,y+78*tick-3,f"{tick:g}",8)
        for tick in (0,3,6,9,12):
            text(x+tick*15-3,y-13,str(tick),8)
        for side,color in (("test_real",green),("test_nonce",clay)):
            points=[]
            for layer in range(13):
                values=data[ft,model,str(layer),side]
                if len(values)!=5:
                    raise ValueError("Incomplete layer")
                points.append((x+15*layer,y+78*mean(values)))
            pdf.setStrokeColor(color)
            pdf.setLineWidth(1.6)
            pdf.setDash([4,2] if side=="test_nonce" else [])
            for left,right in zip(points,points[1:]):
                pdf.line(*left,*right)
            pdf.setDash([])
text(32,31,"Layer 0 = embedding output. Selection used real development data only.    /    "+run.name)
pdf.save()
