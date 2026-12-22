"""Build embedded-font vector figures from the tracked aggregate measurements."""
import csv
import json
from pathlib import Path
from statistics import mean

import reportlab
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, linearlyInterpolatedColor

here = Path(__file__).resolve().parent
reports = here.parents[1] / "reports"
out = here / "fig"
out.mkdir(exist_ok=True)
for font in ("Vera", "VeraBd"):
    pdfmetrics.registerFont(TTFont(font, str(Path(reportlab.__file__).parent/"fonts"/(font+".ttf"))))

ink, blue, red, grey, light, white, gold = map(HexColor, (
    "#192A40", "#006E80", "#B94418", "#52657B", "#DCE6EA", "#FFFFFF", "#9F6106"))
colors = (blue, red, ink)
models = ["berturk","mbert","xlmr"]
names = ["BERTurk","mBERT","XLM-R"]


def data(name):
    return json.loads((reports/"D015"/(name+".json")).read_text())["results"]


def table(name):
    with (reports/"D014"/(name+".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def start(name, height, width=254):
    global c
    c = Canvas(str(out/(name+".pdf")),pagesize=(width,height),invariant=1,initialFontName="Vera")
    c.setTitle(name)
    c.setLineCap(1)


def label(x,y,s,sz=7,col=ink,bold=False,align="center"):
    c.setFillColor(col)
    c.setFont("VeraBd" if bold else "Vera",sz)
    {"left":c.drawString,"right":c.drawRightString,"center":c.drawCentredString}[align](x,y,str(s))


def line(x,y,X,Y,col=light,w=.55):
    c.setLineWidth(w)
    c.setStrokeColor(col)
    c.line(x,y,X,Y)


def rect(x,y,w,h,col):
    c.setFillColor(col)
    c.rect(x,y,w,h,fill=1,stroke=0)


def mark(x,y,col,k=0,r=2.2):
    c.setFillColor(col)
    if k == 0:
        c.circle(x,y,r,stroke=0,fill=1)
    elif k == 1:
        rect(x-r,y-r,2*r,2*r,col)
    else:
        path = c.beginPath()
        path.moveTo(x,y+1.35*r)
        path.lineTo(x-1.2*r,y-r)
        path.lineTo(x+1.2*r,y-r)
        path.close()
        c.drawPath(path,stroke=0,fill=1)


cv, ends = data("crossfit"), data("endings")
assert ends[-1]["crossfit"]["nonce"]["confusion_matrix"] == cv["suffix"]["metrics"]["nonce"]["confusion_matrix"]
assert all(s["metrics"]["nonce"]["n"] == 816 for s in cv.values())
start("folds",117)
for i in range(6):
    x = 53+i*33
    label(x+15,107,"F"+str(i+1),bold=True)
    label(47,92-i*13,"Run "+str(i+1),align="right")
    for j in range(6):
        stage = "Test" if i==j else "Dev" if i==(j+1)%6 else "Fit"
        rect(x,89-j*13,31,11,{"Fit":light,"Dev":blue,"Test":red}[stage])
        label(x+15,91.6-j*13,stage,6.6,ink if stage=="Fit" else white)
for x,txt,col in [(4,"24 pairs / real",grey),(88,"6 pairs / real",blue),(162,"6 pairs / both roots",red)]:
    label(x,6,txt,7,col,True,"left")
c.save()

start("width",136)
label(0,125,"Nonce macro-F1",7.5,ink,True,"left")
label(170,125,"Identical endings",7.5,ink,True,"left")
for i,e in enumerate(ends):
    y=103-23*i
    val=e["crossfit"]["nonce"]["macro_f1"]
    label(1,y,"1" if not i else "1–"+str(i+1),align="left",bold=True)
    rect(24,y-2,118,10,light)
    rect(24,y-2,118*val,10,blue)
    label(147,y,f"{val:.3f}",7.1,blue,True,"left")
    label(246,y,f'{e["identical"]} / 816',7.1,ink,False,"right")
for t in [0,.5,1]:
    x=24+118*t
    line(x,22,x,26,grey)
    label(x,13,f"{t:g}",6.8,grey)
label(0,1,"Character widths included at the right edge",7,grey,False,"left")
c.save()

start("layers",143)
profiles = table("profiles")
x=lambda i:27+18*i
y=lambda v:26+270*(v-.64)
for t in (.65,.70,.75,.80,.85,.90,.95,1):
    line(27,y(t),245,y(t))
    label(22,y(t)-2,f"{t:.2f}",7,grey,False,"right")
for j,m in enumerate(models):
    mark(36+75*j,136,colors[j],j)
    label(42+75*j,133,names[j],7.2,colors[j],True,"left")
    vals = [mean(float(r["test_nonce"]) for r in profiles if r["model"]==m and
                 r["feature"]=="Case" and r["layer"]==str(k)) for k in range(13)]
    for k,v in enumerate(vals):
        if k:
            line(x(k-1),y(vals[k-1]),x(k),y(v),colors[j],1)
        mark(x(k),y(v),colors[j],j,1.85)
for k in range(13):
    label(x(k),14,k)
label(135,2,"Encoder layer (0 = embedding output)",7,grey)
c.save()

start("family",128)
label(0,117,"Change in family accuracy",7.5,ink,True,"left")
label(252,117,"Loss / tie / gain",7.3,ink,True,"right")
order=["suffix","char_ngram",*models]
for j,(m,title) in enumerate(zip(order,["End 1–4","All 1–4",*names])):
    a=cv[m]["family_accuracy"]
    delta=[r["real"]-r["nonce"] for r in a.values()]
    counts=[sum(v>0 for v in delta),sum(v==0 for v in delta),sum(v<0 for v in delta)]
    label(0,97-20*j,title,7.2,ink,False,"left")
    x=42
    for n,col in zip(counts,[red,light,blue]):
        if n:rect(x,94-20*j,n*4,11,col)
        x+=4*n
    label(249,97-20*j," / ".join(str(n) for n in counts),7.5,ink,False,"right")
for j,(col,text) in enumerate([(red,"Nonce lower"),(light,"Tied"),(blue,"Nonce higher")]):
    x=[42,116,159][j]
    rect(x,0,7,7,col)
    label(x+10,1,text,6.6,ink,False,"left")
c.save()

start("errors",146,520)
for i,(model,title) in enumerate([("char_ngram","All positions, 1–4"),("mbert","mBERT"),("suffix","Right edge, 1–4")]):
    meta=cv[model]["metrics"]["nonce"]
    origin=174*i+30
    label(origin+66,136,title,8.3,ink,True)
    for j,case in enumerate(meta["labels"]):
        label(origin+11+j*22,121,case,7.3,grey)
        label(origin-4,104-j*19,case,7.3,grey,False,"right")
    for j,row in enumerate(meta["confusion_matrix"]):
        for k,count in enumerate(row):
            base=blue if j==k else red
            pct=count/sum(row)
            shade=linearlyInterpolatedColor(white,base,0,1,pct**.5)
            rect(origin+k*22,99-j*19,21.3,18.3,shade)
            label(origin+k*22+10.6,105-j*19,count if count else "–",8.1,
                  white if pct>.52 else ink if count else grey,count>0)
c.save()

start("exposure",152)
budget=data("budget")
for t in (0,.25,.5,.75,1):
    x=75+t*171
    line(x,26,x,132)
    label(x,15,f"{t:g}",6.8,grey)
for j,(m,name) in enumerate(zip([*models,"char_ngram","char_ngram_alternate"],[*names,"Char. C=1","Char. C=10"])):
    row=budget[m]
    y=122-22*j
    label(0,y-2,name,7.4,ink,False,"left")
    x=lambda key:75+row[key]*171
    line(x("known_mean"),y,x("novel"),y,grey,1)
    for i,v in enumerate(sorted(row["draws"])):
        mark(75+v*171,y+(i%5-2)*2.3,HexColor("#85B6C0"),0,1)
    mark(x("known_mean"),y,blue,0,2.65)
    mark(x("novel"),y,red,1,2.2)
for x,col,j,txt in [(3,blue,0,"Familiar mean"),(89,red,1,"Withheld")]:
    mark(x,146,col,j)
    label(x+6,143,txt,7,col,True,"left")
label(248,143,"20 training draws",7,grey,False,"right")
label(158,3,"Nonce macro-F1",7,grey)
c.save()

start("pooling",132)
controls = table("controls")
for j,m in enumerate(models):
    origin=2+j*84
    label(origin+39,121,names[j],7.7,ink,True)
    for k,method in enumerate(["first12","mean12","last12"]):
        score=next(float(r["test_nonce"]) for r in controls if r["feature"]=="Case" and r["model"]==m+"/"+method)
        x=origin+3+k*25
        color=[grey,blue,red][k]
        rect(x,14,20,score*95,color)
        label(x+10,17+score*95,f"{score:.3f}"[1:],6.9,ink,True)
        label(x+10,3,["First","Mean","Last"][k],6.7,ink)
    line(origin,14,origin+78,14,grey)
c.save()
