"""Create editable Turkish slides and a matching PDF from D015 and D016 summaries."""
import json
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

study = root.parent/"reports/D016"
res = json.loads((study/"results.json").read_bytes())
data = res["test"]
scores = data["scores"]
primary = scores["common"]
early = json.loads((root.parent/"reports/D015/exploratory.json").read_bytes())["metrics"]
gap = data["berturk_minus_end2"]
fonts = {"r": ("Segoe UI", "segoeui"), "b": ("Segoe UI", "segoeuib"),
         "h": ("Georgia", "georgia"), "H": ("Georgia", "georgiab")}
for key, (_, file) in fonts.items():
    fm.registerFont(TTFont(key, "C:/Windows/Fonts/"+file+".ttf"))
W, H = 960, 540
ppt = Presentation()
ppt.slide_width, ppt.slide_height = Pt(W), Pt(H)
pdf = Canvas(str(root/"D016-Sunum.pdf"), pagesize=(W, H), initialFontName="r", invariant=1)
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
    text(48,505,"TÜRKÇE MORFOLOJİ     /     D014–D016     •     22 ARALIK 2026",10,"b",light)
    text(686,505,"UD Turkish BOUN     /     09521f40",10,"r",light)
def note(s):
    page.notes_slide.notes_text_frame.text=s
def f(x):
    return f"{x:.3f}".replace(".",",")
def takeaway(s):
    box(48,437,5,32,light)
    text(66,438,s,18,"b",light)


def pct(x):
    return ("%0.1f"%(100*x)).replace(".",",")
def num(n):
    return f"{n:,}".replace(",",".")
def bars(items, top=161, step=51):
    for j,(label,z,color) in enumerate(items):
        y=top+j*step
        text(48,y,label,17,"b",width=222)
        box(280,y+4,493,15,"DFE9E6")
        box(280,y+4,z*493,15,color)
        text(796,y-3,f(z),20,"b")
def block(i,head,detail):
    y=144+91*i
    text(48,y,"0"+str(i+1),18,"b",light,50)
    text(110,y-2,head,21,"b")
    text(110,y+29,detail,17,"r",muted)
def val(k,side="nonce"):
    return early[k]["primary"][side]["macro_f1"]
def score(k,subset="common",metric="macro_f1"):
    return scores[subset][k][metric]

start("TÜRKÇE BİÇİMBİLİM    /    DENEYSEL ÇALIŞMA",dark=True)
text(48,86,"Türkçede hâli anlamak için",42,"H")
text(48,146,"son iki harf yeter mi?",42,"H")
text(48,255,"kutu",61,"h",mint,164)
text(212,255,"· lar · ımız · dan",61,"h",amber)
text(48,420,"Halil Abacı    /    Fatmanur Bulut    /    Samet Ünsal",19,"b")
note("Dinleyiciden önce kutularımızdan sözcüğünün hâlini bulmasını isteyin. Araştırma, Türkçenin altı ad hâlini tek bir sözcükten ayırt etmeyi ölçüyor.")

start("SORU","Kök değiştiğinde hangi ipuçları kalıyor?")
for j,word in enumerate(("kutularımızd","gupularımızd")):
    y=146+j*96
    text(51,y,word,46,"h")
    x=51+fm.stringWidth(word,"h",46)
    text(x,y,"an",46,"H",orange,100)
    text(610,y+16,["Gerçek kök","Yapay kök"][j],19,"b",teal)
text(48,352,"İki sözcükte de “-dan” ayrılma hâlini gösteriyor.",21,"r")
takeaway("En basit yönteme yalnızca “n” ve “an” bilgilerini verdik.")
note("Uydurulan kök ünlüleri koruyor. Karakter modelinin ek sınırını veya kelimenin anlamını bilmesi gerekmiyor.")

start("YÖNTEM","Üç aşamada aynı soruyu sınadık")
block(0,"Pilot   /   1.632 biçim, 36 kök çifti","Beş dilbilgisel özelliği taradık. Ayrıntılı inceleme için hâli seçtik.")
block(1,"Dengeli deney   /   14.400 biçim, 240 kök çifti","96 çift eğitim, 24 çift ayar, 120 çift test için ayrıldı. Eğitimde gerçek kökleri kullandık.")
block(2,"Doğal Türkçe   /   UD Turkish BOUN","Önce geliştirme bölümünü inceledik. Teste geçmeden önce yöntemi ve ölçütü sabitledik.")
takeaway("Her sözcüğü tek başına verdik. Altı hâlin F1 puanını eşit ağırlıkla ortaladık.")
note("Yalın, belirtme, yönelme, bulunma, ayrılma ve ilgi hâlleri değerlendirildi. Dondurulmuş modellerin temsillerinden doğrusal sınıflandırıcıyla tahmin ürettik.")

start("ÜRETİLMİŞ VERİ    /    3.600 YAPAY BİÇİM","Son iki harf güçlü bir ipucu verdi")
bars([(a,val(k),c) for a,k,c in [
    ("Son iki harf","end2",orange),("Tüm konumlar","char",teal),("BERTurk ortalama","berturk",teal),
    ("mBERT ortalama","mbert",teal),("XLM-R ortalama","xlmr",teal)]])
takeaway("3.600 eşleşmenin 3.547’sinde kökü değiştirince son iki harf aynı kaldı.")
note("Grafikteki değerler makro-F1. Son iki harf yönteminin 50 hatasının 46’sı 120 eksiz kökte ortaya çıktı. Yüksek başarı, modellerin hangi bilgiyi kullandığını tek başına göstermiyor.")

start("KÖK DEĞİŞİMİ    /    120 TEST AİLESİ","Temsili nasıl okuduğumuz sonucu etkiliyor")
for i,(title,k) in enumerate([("BERTurk","berturk"),("mBERT","mbert"),("XLM-R","xlmr")]):
    x=48+294*i
    text(x,153,title,23,"b")
    text(x,211,f(val(k))+"   →   "+f(val(k+"_last")),25,"b",teal,258)
    text(x,254,"Ortalama         Son parça",15,"r",muted,258)
    box(x,303,252,12,"DDE8E2")
    box(x,303,252*val(k),12,teal)
    box(x,324,252,12,"DDE8E2")
    box(x,324,252*val(k+"_last"),12,orange)
text(48,379,"Yapay köklerde üç modelin de makro-F1 puanı son parçayla yükseldi.",18)
takeaway("BERTurk ortalaması için aile başına gerçek–yapay farkı 8,12 puan.")
note("Katmanlar pilottan sabit. Sırasıyla 2, 5 ve 1. Tüm parçaların ortalamasını veya son parçayı kullandık. 10.000 eşli aile örneklemesiyle BERTurk farkının yüzde 95 aralığı 5,51 ile 10,96 puan.")

start("DOĞAL METİN    /    GELİŞTİRME BÖLÜMÜ","Aynı son, iki farklı hâl",True)
for j,(stem,case) in enumerate([("ins","Yalın"),("masad","Ayrılma")]):
    x=48+j*435
    text(x,164,stem,63,"h")
    text(x+fm.stringWidth(stem,"h",63),164,"an",63,"H",amber,150)
    text(x,265,case,25,"b",mint)
text(48,358,"3.502 kullanımda 264 ayrı sözcük sonunun 66’sı birden fazla hâlde görüldü.",19)
takeaway("Son iki harfe bakan bir yöntem bu iki örneğe aynı etiketi vermek zorunda.")
note("Bu iki sözcük geliştirme bölümündeki farklı etiketleri örnekliyor. Test bölümündeki karşılaştırmanın kurallarını bu gözlemden sonra yazdık.")

start("BOUN    /    AYRI TEST BÖLÜMÜ",num(data["aligned"])+" ad kullanımında sıralama değişti")
bars([(a,score(k),c) for a,k,c in [
    ("BERTurk ortalama","berturk",teal),("Son iki harf","end2",orange),("Tüm konumlar","char",teal),
    ("mBERT ortalama","mbert",teal),("XLM-R ortalama","xlmr",teal)]])
lo,hi=gap["percentiles"]
takeaway(f'BERTurk farkı {pct(gap["estimate"])} puan. Cümle düzeyinde %95 aralık {pct(lo)} ile {pct(hi)} puan.')
note("Aynı cümlenin adlarını birlikte yeniden örnekledik. İki model aynı 10.000 çekilişi paylaştı. Bu aralık eldeki sınıflandırıcılar için geçerlidir. Puanlar makro-F1.")

start("ZORLUK DENEYİ    /    DOĞRU CEVAP ORANI","Sözcük sonunu sabit tuttuğumuzda")
b=scores["balanced"]
text(48,138,f'{data["balanced_endings"]} farklı son için her gözlenen hâlden eşit sayıda örnek seçtik. Toplam {num(b["end2"]["n"])} kullanım.',17)
bars([("BERTurk ortalama",b["berturk"]["accuracy"],teal),("Son iki harf",b["end2"]["accuracy"],orange),
      ("İki harf için üst sınır",data["ceiling"],muted)],201,60)
takeaway("Bu alt kümede her son için tek bir hâl tahmin etmenin sınırı hesaplanabiliyor.")
note("Buradaki ölçüt doğruluk oranıdır. Etiketleri örneklem seçmek için kullandık. Bu örneklemin doğal metindeki sıklıkları temsil etmediğini vurgulayın.")

start("SINIRLAR","Sonuçları nerede dikkatli yorumlamalıyız?")
block(0,"İnsan incelemesinin kapsamı","14.400 biçimin 184’ü inceleme kartlarında gösterildi. 21 anlaşmazlık dışarıda tutuldu.")
block(1,"Çekim örüntülerinin kapsamı","Dengeli üretimde üçüncü kişi iyeliği ile iyeliksiz belirtme ve ilgi hâlleri eksik.")
block(2,"Doğal metnin kapsamı","Bir derlem kullandık. Dil modellerinin ön eğitimde gördükleri sözcükleri bilmiyoruz.")
takeaway("Yüksek puandan modelin Türkçeyi hangi kuralla işlediği sonucunu çıkaramayız.")
note("İnceleyen çiftleri için kappa −0,148, 0 ve 0. Otomatik denetimden geçen biçimlerin tamamı insan onaylı sayılamaz.")

start("SONUÇ    /    KAYNAKLAR","İyi bir test, ipuçlarını da sınamalı",True)
text(48,153,"Kökü değiştirmek çoğu zaman sözcüğün sonunu korudu.",23,"b")
text(48,211,"Aynı son farklı hâllere karşılık gelince iki harf yetersiz kaldı.",23,"b",mint)
text(48,291,"Yöntem   /   Şahin vd. (2020), Ács vd. (2021), Ismayilzada vd. (2025)",16)
text(48,329,"Veri   /   UD Turkish GB ve UD Turkish BOUN, Türk vd. (2022), Marşan vd. (2022)",16)
text(48,367,"Deney kayıtları   /   D014 pilotu, D015 genişletilmiş deney, D016 test incelemesi",16)
takeaway("Halil Abacı     •     Fatmanur Bulut     •     Samet Ünsal")
note("Tam kaynakça, modeller, deney komutları ve yapay zekâ desteği makale ve teslim eklerinde açıklanmıştır.")
pdf.save()
ppt.save(root/"D016-Sunum.pptx")
