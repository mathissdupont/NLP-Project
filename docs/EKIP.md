# 280 kök çiftinin ekip incelemesi

**Arşiv.** Güncel ekip dağılımı için [kısa inceleme](KISA.md) kullanılıyor. Buradaki tam inceleme dosyaları ayrı tutulur.

Yeni havuzda toplam 16.800 biçim var. Her satırda gerçek ve yapay sözcüğün karşılıklı çekimi gösteriliyor. 30 satır için tek bir çift kararı veriliyor. Her çift iki farklı kişiye atanmış durumda. Atamalar model başarısına dayanmıyor. Üç kişilik bu dağılım önceki iki tam formun yerini alıyor. Eski A ve B dosyalarını karıştırmayın.

| İnceleyen | Açılacak dosya | Çift | Geri verilecek dosya |
| --- | --- | ---: | --- |
| Samet | review-Samet.html | 186 | D015-Samet.jsonl |
| Halil | review-Halil.html | 187 | D015-Halil.jsonl |
| Fatmanur | review-Fatmanur.html | 187 | D015-Fatmanur.jsonl |

## Nasıl ilerleyeceğiz?

1. Herkes yalnız kendi HTML dosyasını bilgisayarına kaydedip Chrome veya Edge'de açsın. İsim hazır geliyor. Proje veya Python kurulumu gerekmiyor.
2. İlk sözcüğün kaynakta ad olarak geçtiğini formdaki kaynak kaydıyla karşılaştırın. Yapay kökü sesli okuyun. Bir sözcük, yer adı, kişi adı veya yanlışlıkla başka bir çekimli biçim gibi okunup okunmadığını düşünün.
3. 30 satırın tamamında gerçek ve yapay biçimleri karşılaştırın. Eklerin köke uyumunu ve hâl, sayı, iyelik sütunlarını kontrol edin. Sarı satır, çözümleyicinin gerçek sözcük için birden fazla okuma bulduğu anlamına gelir. Tek başına ret sebebi sayılmaz.
4. Kararı ve gerekçeyi yazıp kaydedin. Kabulde kontrol kutusunu yalnız gerçekten incelediyseniz işaretleyin. Her molada JSONL indirin. Aynı dosyayı aynı tarayıcıda açınca yerel kayıt görünür. Boş gelirse son JSONL yedeğini yükleyin.
5. Kendi sayacınız tamamlanınca son JSONL dosyanızı Samet'e iletin. Kararları bağımsız verin. İlk dışa aktarımları değiştirmeden saklayın.

## Karar örnekleri

- **Kabul** için gerçek ad düzenli, yapay kök okunabilir ve tüm biçimler uyumlu olmalı. Örnek gerekçe “Kaynak ad olarak doğrulandı, yapay kök okunabiliyor ve 30 çekim uyumlu.”
- **Ret** için tek bir açık hata yeterli. Örnek gerekçe “12. satırda çoğul denmiş ama sözcükte çoğul eki yok.”
- **Kararsız** için satırı ve şüpheyi yazın. Örnek gerekçe “3. satırın son ünlüsü hem köke ait olabilir hem belirtme eki olabilir.”

## Ekip içi birleştirme

Üç dosyayı yerel data/processed/matched-case-02 klasöründe koruyun. İlk dosyalarla tam veya kısmi kontrol için aşağıdaki komut çalışır.

~~~powershell
$env:PYTHONPATH = "src"
$p = "data/processed/matched-case-02"
python -m turkish_morphology.publication.review compare "$p/D015-Samet.jsonl" "$p/D015-Halil.jsonl" "$p/D015-Fatmanur.jsonl" --out "$p/ilk-kontrol.json"
~~~

Eksik çiftler kişi bazında, kararsız ve farklı oylar çift bazında listelenir. İlk turun uyumu yalnız aynı çifte bakan iki kişi arasında hesaplanır. Samet, çözülemeyen çiftleri gerekçeleriyle ekibe getirir. İlk kararları saklayın. Anlaşmazlığı giderebilirseniz ikinci tur dosyalarını ayrı kaydedin. Bir kayıt için görüş birliği yoksa kabul edilmiş saymayın.

Eksik veya açık uyuşmazlık kalmadığında en az 240 ortak kabul varsa araç 96 eğitim, 24 geliştirme ve 120 test çifti önerir. Bu envanter ayrı bir veri sürümüdür. Mevcut 1.632 biçimlik çalışmanın deney sonuçlarına eklenmemiştir. Ham dosyalar ve kişi kararları makale paketinin dışındadır.
