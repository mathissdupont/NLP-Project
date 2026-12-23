# D015 kısa inceleme

**İlk tur tamamlandı.** Üç dosyada 186 karar ve 93 kart doğrulandı. 72 kartta ortak kabul, 21 kartta görüş ayrılığı var. [Ayrı keşifsel çalışmada](../paper/expanded/README.md) görüş ayrılığı olan 21 kök çifti kullanılmadı. İlk oylar, tam inceleme kuralları ve bekleyen aday etiketleri korundu.

Güncel dağıtım **D015-short-v1**. Eski tam inceleme formlarını ve çıktıları ayrı saklayın. Kısa formda karar yalnız ekranda gösterilen satırlar ve kök çifti hakkında verilir. Kısa incelemenin veri kapsamı eski tam inceleme protokolünden farklıdır.

| Kişi | Dosya | Kart | Karşılaştırılan satır |
| --- | --- | ---: | ---: |
| Samet | Kisa-Samet.html | 62 | 86 |
| Halil | Kisa-Halil.html | 62 | 89 |
| Fatmanur | Kisa-Fatmanur.html | 62 | 89 |

Her kişi kendi dosyasını tarayıcıda açar ve bağımsız karar verir. Uygun seçeneği yalnız görünen satırlar için onay kaydeder. Diğer seçeneklerde gerekçe seçilir veya yazılır. Yanlış karar geri dönülerek düzeltilebilir. Yerel kayıtlar dosya ve tarayıcıya bağlıdır. Her molada JSONL indirin. Boş bir tarayıcıda Yükle ile yedeği geri alabilirsiniz. 62/62 olunca son dosyayı Samet'e iletin.

## Otomatik tarama ve kapsam

- Üç kaynak, önceki tarama kayıtları, mevcut SHA-256 değerleri, yüzeyler, ek dizileri, segmentler ve etiketler yerel verilerle karşılaştırıldı. Kod her iki kökün çekimlerini aynı üreticiyle tekrar oluşturur. Bu adım üreticideki ortak kurallara bağımlıdır.
- Zeyrek 0.1.3 ile daha önce çoklu okuma veren 2.544 gerçek biçim yeniden çözümlendi. Son ad grubunda farklı hâl olasılığı bulunan 76 satır işaretlendi. Aynı hâli veren ek okumalar tek başına şüphe sayılmadı. Özel adlar ve seyrek çözümlemeler de uyarı üretebilir.
- Türkçe harfler sadeleştirildiğinde kaynaklarla olası eşleşmeler, bazı ek benzeri kök sonları ve üçlü ünsüz dizileri tarandı. Ek olarak altı yapay kök elle olası sözcük veya ad benzerliği nedeniyle inceleme listesine alındı. Bu uyarıların hiçbiri tek başına ret kararı değildir.
- 69 çiftte 108 işaretli satırın tümü korundu. Kalan 211 çiftten 24 farklı çift, her birinden bir satır seçildi. Sürüm, 4821 tohumu ve kimlikler üzerinden SHA-256 sıralaması kullanıldı. 24 sayısı pratik bir örnekleme tercihidir. Bu tasarım tüm havuzun doğruluğunu kanıtlamaz.
- 93 kartta toplam 132 eşleştirilmiş satır, yani 264 biçim iki kişiye gösterilir. Kalan 16.536 biçim yalnızca otomatik kontroller kapsamındadır. Eksik yanıtlar dâhil hiçbir insan oyu üretilmez. Kart kararlarını diğer satırlara veya 280 çiftin tümüne genellemeyin. Uyum sadece ortak görülen kartlarda hesaplanır.
- Sonuçlar şüpheli ve rastgele bölümler için ayrı sayılır. Rastgele bölümde eksik yanıt veya ortak kabul dışındaki kararları inceleyin. Gerçek bir hata saptanırsa ilgili hata sınıfını havuzda tekrar tarayın ve örneklemi genişletin. Bu işlem eğitim veya test ayrımı yapmaz. Deney sonuçlarına kısa formdaki kontrol kapsamı ayrıca yazılmalıdır.

## Yerel araç

Yalnız yeni üretimde, önceki işlenmiş havuz ve kaynaklar hazırken requirements/publication.txt bağımlılıklarıyla scan komutu çalıştırılır. Mevcut planı tekrar üretmek gerekmez. Aşağıdaki komutlar mevcut planı doğrular. Form üretiminde yeni, boş bir hedef adı seçin. Karşılaştırma için indirilen dosyalar işlenmiş havuz dizininde tutulur.

~~~powershell
$env:PYTHONPATH = "src"
$p = "data/processed/matched-case-02"
python -m turkish_morphology.publication.quick forms "$p/kisa-formlar"
python -m turkish_morphology.publication.quick compare "$p/D015-Kisa-Samet.jsonl" "$p/D015-Kisa-Halil.jsonl" "$p/D015-Kisa-Fatmanur.jsonl" --out "$p/kisa-sonuc.json"
~~~

[Kontrol özetinde](../reports/D015/short-audit.json) kişisel yanıt yoktur. Kısa form planı, doldurulmuş dosyalar ve kaynak örnekleri yerel kalır.
