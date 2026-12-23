"""Create editable slides and a matching PDF from the verified D014 tables."""
import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_AUTO_SIZE, MSO_ANCHOR
from pptx.util import Pt
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

root = Path(__file__).parent
run = Path(sys.argv[1])
audit = json.loads((run/"analysis/audit.json").read_text())
if audit["run_id"] != "20261221T150517354489Z-24a78dd6":
    raise ValueError("Review slide commentary before changing the run")
values = {(v["feature"], v["model"]): v for v in audit["results"]}
def diag(file):
    return json.loads((run/"diagnostics"/(file+".json")).read_text())
fonts = {"r": ("Segoe UI", "segoeui"), "b": ("Segoe UI", "segoeuib"),
         "h": ("Georgia", "georgia"), "H": ("Georgia", "georgiab")}
for key, (_, file) in fonts.items():
    fm.registerFont(TTFont(key, "C:/Windows/Fonts/"+file+".ttf"))
W, H = 960, 540
ppt = Presentation()
ppt.slide_width, ppt.slide_height = Pt(W), Pt(H)
pdf = Canvas(str(root/"Turkce-morfoloji.pdf"), pagesize=(W, H))
pdf.setTitle("Kök değişince ekleri hâlâ okuyabiliyor muyuz?")
ink, muted, paper, white = "103631","49625D","FAF9F2","FFFFFF"
teal, mint, orange, amber, rule = "006D60","A8F0CE","B94524","FFB075","D6E2DA"
def box(x,y,w,h,color):
    if w <= 0:
        return
    assert 0 <= x and 0 <= y and x+w <= W+.01 and y+h <= H+.01
    shape = page.shapes.add_shape(MSO_SHAPE.RECTANGLE,Pt(x),Pt(y),Pt(w),Pt(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb=RGBColor.from_string(color)
    shape.line.fill.background()
    shape.shadow.inherit=False
    pdf.setFillColor(HexColor("#"+color))
    pdf.rect(x,H-y-h,w,h,stroke=0,fill=1)

def text(x,y,s,sz=18,face="r",color=None,width=None):
    color = color or fg
    w = width or W-x-42
    while fm.stringWidth(s,face,sz)>w*.973:
        sz -= .25
    assert sz >= 9 and y+sz*1.25 <= H, s
    t=page.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(sz*1.4)).text_frame
    t.auto_size=MSO_AUTO_SIZE.NONE
    t.margin_left=t.margin_top=t.margin_right=t.margin_bottom=0
    t.vertical_anchor=MSO_ANCHOR.TOP
    t.word_wrap=False
    p=t.paragraphs[0]
    p.space_after=Pt(0)
    r=p.add_run()
    r.text=s
    r.font.name=fonts[face][0]
    r.font.size=Pt(sz)
    r.font.bold=face in ("b","H")
    r.font.color.rgb=RGBColor.from_string(color)
    pdf.setFont(face,sz)
    pdf.setFillColor(HexColor("#"+color))
    pdf.drawString(x,H-y-sz,s)

def start(section, title="", dark=False):
    global page, fg, light
    if len(ppt.slides):
        pdf.showPage()
    page=ppt.slides.add_slide(ppt.slide_layouts[6])
    fg = paper if dark else ink
    light = mint if dark else teal
    box(0,0,W,H,ink if dark else paper)
    text(48,24,section.upper().replace("İ","İ"),12,"b",light)
    text(846,24,f"{len(ppt.slides):02d}    /    10",12,"b",light)
    box(48,53,864,1,"4D736B" if dark else rule)
    if title:
        text(48,72,title,32,"H")
    text(48,505,"TÜRKÇE MORFOLOJİ     /     D014     •     21 ARALIK 2026",10,"b",light)
    text(686,505,"20261221T150517354489Z-24a78dd6",10,"r",light)
def note(s):
    page.notes_slide.notes_text_frame.text=s
def f(x):
    return f"{x:.3f}".replace(".",",")
def rows(ft, models, names, scores, y=177):
    for j,m in enumerate(models):
        yy=y+j*53
        text(48,yy,names[j],18,"b",width=176)
        z=scores[j]
        box(240,yy+5,530,15,"E0E8E1")
        box(240,yy+5,z*530,15,orange if m=="char_ngram" else teal)
        text(795,yy-3,f(z),20,"b")
def takeaway(s):
    box(48,437,5,32,light)
    text(66,438,s,18,"b",light)

models=["char_ngram","berturk","mbert","xlmr"]
names=["Karakter","BERTurk","mBERT","XLM-R"]
tasks=["Number","Case","Possession","Person[psor]","Number[psor]"]
titles=["Adın sayısı","Hâl","İyelik varlığı","İyelik kişisi","İyelik sayısı"]

start("DOĞAL DİL İŞLEME     /     ARAŞTIRMA SUNUMU",dark=True)
text(48,89,"Kök değişince ekleri",46,"H")
text(48,149,"hâlâ okuyabiliyor muyuz?",46,"H")
text(48,261,"gupu",65,"h",mint,168)
text(212,261,"· lar · ımız · dan",65,"h",amber)
text(48,364,"BERTurk, mBERT ve XLM-R ile eşleştirilmiş Türkçe adlar",21)
text(48,445,"Halil Abacı      •      Fatmanur Bulut      •      Samet Ünsal",16,"b",mint)
note("Gupu diye bir nesneyi tanımadığımızı varsayalım. Gupularımızdan dediğimde bu nesneler kime ait?")

start("01      /      SORU","İki kök, aynı ekler")
for x,label in [(52,"KÖK"),(268,"SAYI"),(473,"İYELİK"),(684,"HÂL")]:
    text(x,160,label,13,"b",muted)
for y,stem in [(194,"kutu"),(269,"gupu")]:
    for x,part in zip([52,268,473,684],[stem,"lar","ımız","dan"]):
        text(x,y,part,43,"H",orange if part=="gupu" else teal)
for x,label in [(52,"gerçek / uydurma"),(268,"çoğul"),(473,"bizim"),(684,"ayrılma")]:
    text(x,356,label,18,"r",muted)
takeaway("Kökü değiştiriyoruz. Eklerin biçimi ve hedef etiketler aynı kalıyor.")
note("Bu iki biçim test grubunda yer alıyor. Önce çoğul, sonra birinci çoğul iyelik ve ayrılma ekini okuyun.")

start("02      /      VERİ","1.632 sözcük, 36 kök çifti")
for x,big,cap in [(48,"328","İlk inceleme"),(345,"1.304","Ek aday"),(644,"1.632","Toplam biçim")]:
    text(x,147,big,48,"H",teal)
    text(x,214,cap,17,"b",muted)
text(48,288,"Üç inceleyen ilk grupta 278 çözümlemede uzlaştı.",22,"b")
text(48,332,"Ekip, kalan 50 çözümlemeyi ve genişletilmiş havuzu ortak kararla kabul etti.",18)
text(48,368,"Bireysel inceleme dosyaları ilk 328 sözcüğü kapsıyor.",18)
takeaway("816 gerçek köklü biçimin her biri için aynı etiketleri taşıyan bir eş var.")
note("24 kayıt karar bakımından, 26 kayıt çözümleme bakımından farklıydı. Ekip kararı eski oyları değiştirmedi.")

start("03      /      YÖNTEM","Eğitimde yalnızca gerçek sözcükler var")
for i,(lab,count,detail) in enumerate([("EĞİTİM","26 çift","550 gerçek sözcük"),("GELİŞTİRME","5 çift","133 gerçek + 133 uydurma"),("TEST","5 çift","133 gerçek + 133 uydurma")]):
    x=[48,346,642][i]
    box(x,145,264,3,teal if i<2 else orange)
    text(x,164,lab,14,"b",muted)
    text(x,195,count,34,"H")
    text(x,251,detail,17,"r",width=265)
text(48,321,"Her modelin 13 katmanında beş dil bilgisi özelliğini sınadık.",20,"b")
text(48,363,"Katman ve düzenlileştirme seçimini gerçek geliştirme sözcükleriyle yaptık.",18)
takeaway("Aynı kökün farklı çekimleri farklı gruplara geçmedi.")
note("550 yapay eğitim eşini denetim için sakladık. Sınıflandırıcı bu sözcüklerle eğitilmedi. Her model sabit kaldı.")

start("04      /      SONUÇLAR","Karakter yöntemi üç görevde önde")
text(48,127,"Uydurma sözcüklerde makro F1   •   1,000 tam başarı",16,"r",muted)
for x,title in zip([48,337,498,647,798],["Özellik"]+names):
    text(x,173,title,16,"b",muted)
for i,(ft,label) in enumerate(zip(tasks,titles)):
    y=207+43*i
    box(48,y-4,864,1,rule)
    text(48,y,label,18,"b")
    v=[values[ft,m]["test_nonce"] for m in models]
    for x,z in zip([337,498,647,798],v):
        text(x,y,f(z),19,"b" if z==max(v) else "r",orange if z==max(v) else ink)
takeaway("XLM-R hâl ve iyelik sayısında en yüksek puanı aldı.")
note("Her grubun 133 sözcüğü var. İyelik kişisi ve sayısında yalnızca 98 iyelikli örneği aldık. Bu tablo model sıralamasının genellenebileceğini göstermez.")

start("05      /      HÂL","Hâl tahmininde üç dil modeli de öne geçti")
text(48,125,"Uydurma kökler    /    133 örnek    /    6 hâl    /    makro F1",16,"r",muted)
rows("Case",models,names,[values["Case",m]["test_nonce"] for m in models])
text(48,390,"BERTurk gerçek köklerde 0,993, uydurma köklerde 0,871 aldı.",18,"r",muted)
takeaway("BERTurk için iki grup arasındaki fark 0,122 puan.")
note("Fark, gerçek puandan yapay puanın çıkarılmasıyla hesaplandı. Pozitif değer yapay köklerdeki düşüşü ifade eder.")

start("06      /      EK DİZİLERİ","Yeni ek dizilerinde sıralama değişti")
text(48,125,"Eğitimden çıkardığımız 7 test dizisi    /    20 uydurma biçim    /    hâl makro F1",16,"r",muted)
comp=diag("composition")
def comp_case(m):
    choices=[q for q in comp if q["feature"]=="Case" and q["model"].split("/")[0]==m]
    return max(choices,key=lambda q:q["groups"]["dev_real"]["macro_f1"])["groups"]["test_nonce"]["macro_f1"]
rows("Case",models,names,[comp_case(m) for m in models])
text(48,390,"Her ek eğitimde vardı. Testteki diziler bir bütün olarak yeniydi.",18,"r",muted)
takeaway("Bu ek deneyde hem eğitim kümesi hem test örnekleri değişti.")
note("Karakter yönteminin 0,845 puanı bu küçük örneklem için geçerli. Önceki deneyle doğrudan nedensel kıyas yapılamaz.")

start("07      /      KONTROL","Sözcüğün son parçası hâl için bilgi taşıyor")
text(48,133,"Aynı 12. katmanda üç farklı okuma    /    uydurma kökler    /    hâl makro F1",16,"r",muted)
for x,title in zip([48,310,526,745],["Model","İlk parça","Ortalama","Son parça"]):
    text(x,193,title,17,"b",muted)
ctrl=diag("controls")
for j,m in enumerate(models[1:]):
    y=235+j*53
    text(48,y,names[j+1],22,"b")
    for x,k in zip([310,526,745],["first12","mean12","last12"]):
        score=next(s for s in ctrl if s["model"]==m+"/"+k and s["feature"]=="Case")
        text(x,y,f(score["groups"]["test_nonce"]["macro_f1"]),22,"b",orange if k=="last12" else teal)
takeaway("Son parçayı kullanmak üç modelde de hâl puanını artırdı.")
note("Bu sonuç ek kontrol deneyine ait. Ana deneydeki ortalama alma kuralını sonradan değiştirmedik.")

start("08      /      BELİRSİZLİK","133 biçim, yalnızca beş test kökü")
for j,(name,n) in enumerate([("kutu",56),("kömür",44),("pencere",13),("palto",12),("deniz",8)]):
    y=150+47*j
    text(48,y,name,20,"b")
    box(210,y+6,n*10,14,orange if j<2 else teal)
    text(225+n*10,y,str(n),18,"b")
text(48,392,"İlk iki kök daha önce de incelendi. Her gruptaki 133 biçimin 100’ü bu iki kökten.",17,"r",muted)
takeaway("2.000 tekrarın her birinde sözcükleri kök çiftleriyle birlikte örnekledik.")
note("BERTurk hâl farkı için yüzde 95 aralık 0,040 ile 0,326. Kök sayısı küçük olduğu için sonuç betimleyici.")

start("09      /      SONUÇ",dark=True)
text(48,95,"Ekleri okumak mümkün.",40,"H")
text(48,157,"Bunu hangi ipucu sağlıyor?",40,"H",mint)
text(48,266,"Karakter dizileri çoğul ve iyelik için güçlü ipuçları sundu.",21)
text(48,312,"Dil modelleri tanıdık ek dizilerinde hâli daha iyi ayırdı.",21)
text(48,358,"Kural öğrenme iddiası için yeni köklerle bağımsız sınama gerekiyor.",21)
takeaway("Bir sonraki sınama için 24 yeni kök çifti incelemeye hazır.")
note("Kök değişimi ve ek dizilerini ayrı sınadık. Yeni aileler insan incelemesi tamamlanmadan puanlanmayacak. Kaynak ve yöntem ayrıntıları İngilizce makalede.")
pdf.save()
ppt.save(root/"Turkce-morfoloji.pptx")
