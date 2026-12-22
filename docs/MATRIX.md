# Üç modelle ön deneme

## 1. Havuz kaydı

21 Aralık 2026 tarihinde [envanter özetini](../data/pilot-extension-v1.receipt.json) oluşturduk. Samet genişletilmiş havuzun ekipçe gözden geçirildiğini bildirdi. Kişi başına dışa aktarılan karar dosyaları ilk 328 kaydı kapsıyor. Bu bildirimden yeni kişi oyları türetilmedi.

| Kayıt durumu | Adet |
| --- | ---: |
| İlk üç dosyada çözümleme anahtarıyla tam uzlaşma | 278 |
| Karar uyuşmazlığı | 24 |
| Çözümleme uyuşmazlığı | 26 |
| Otomatik genişletmeden gelen aday | 1.176 |
| Çıplak kök uzlaşması bekleyen ailelerden gelen ek aday | 128 |
| Toplam | 1.632 |

36 kök çiftinden 816 gerçek ve 816 yapay köklü biçim var. Bu kümenin tamamı pilot kapsamındadır. Ana deneyde bağımsız test için pilotta denenmiş aileleri hariç tutun. [Kaynak, üretim ve inceleme kuralları](PILOT_EXTENSION.md) geçerlidir.

Kayıt komutu yerel kaynakları ve üç inceleme dosyasını kullanarak üretimi tekrarlar. Mevcut genişletme dosyalarının özetlerini karşılaştırır. Çıktı yolu yeni olmalıdır. Özgün dosyaları, köken kayıtlarını ve oyları saklayın.

```powershell
$env:PYTHONPATH = "src"
$logs = "data/processed/pilot-reviews-20261220"
.\.venv-ml\Scripts\python.exe -m turkish_morphology.data.register_pool data/processed/pilot-v1-pending "$logs/review-A.jsonl" "$logs/review-B.jsonl" "$logs/review-C.jsonl" --extension data/processed/pilot-extension-v1 --output data/processed/registered-1632-replay
```

`pool.jsonl` özgün birleşik envanterin kopyasıdır. `inventory.csv` satır bazında kaynak ve kararları gösterir. `manifest.json` dosyasında kayıt zamanı, bütünlük bilgileri ve ayrılması gereken kökler bulunur. Yerel dosyaları Git dışında tutun. Havuzu otomatik olarak eğitim verisine dönüştürmeyin.

## 2. Deney

Proje kökünde Windows ve Python 3.12 ile ilk kurulum aşağıdaki gibidir. Bu makinede ortam hazırdır. İlk indirme yalnızca modeller yerel önbellekte yoksa gereklidir.

```powershell
py -3.12 -m venv .venv-ml
.\.venv-ml\Scripts\python.exe -m pip install -r requirements/matrix-windows-py312.txt
.\run-matrix.ps1 -AllowDownload
```

Sabitlenmiş modeller `.cache/hf` altındayken çevrimdışı çalıştırın.

```powershell
.\run-matrix.ps1
```

Başka bir platformda ML ortamında `PYTHONPATH=src python -m turkish_morphology.matrix` kullanın. İndirmeleri açmak için `--allow-download` ekleyin. Yerel veriler Git dışında olduğu için yeni bir makinede önce [D012 seçimini](PILOT_REVIEW.md#5-optional-exploratory-run-before-adjudication) üretin. Farklı bir onaylı, kök çiftlerine göre bölünmüş pilot için PowerShell komutuna `-Dataset <dosya.jsonl>` eklenebilir. Bekleyen envanter ve bölünmemiş kayıtlar doğrulamadan geçmez.

## 3. Sonuçların okunması

[Deney ayarları](../configs/matrix.toml) varsayılan olarak D012'nin 240 kaydını kullanır. Yalnızca gerçek eğitim sözcükleriyle sınıflandırıcı eğitilir. Her modelin hizalama kayıpları birleştirilir. Uygun eşler birlikte dışarıda kalır. Çoğunluk, karakter n-gram ve üç model aynı sıradaki kayıtları kullanır. Her model sabittir. Her görev için 13 katman ve beş tohum değerlendirilir. Düzenlileştirme seçimi gerçek geliştirme verisinde yapılır. En yüksek ortalama gerçek geliştirme makro F1 değerini veren katman seçilir. Eşitlikte küçük katman numarası kazanır.

Her çalıştırma `results/runs/matrix/<kimlik>/` içinde ayrı bir dizin oluşturur.

- `sonuclar.html` tarayıcıda çevrimdışı açılır. `comparison.csv` ve `comparison.json` beş görevde seçilen katmanları ve iki karşılaştırma yöntemini gösterir. Fark, gerçek test makro F1 eksi yapay test makro F1 değeridir.
- `scores/` tüm katman puanlarını, tahminleri, seçimleri, giriş kimliklerini ve dosya özetlerini saklar.
- Model dizinleri belirteç hizalamasını, süreleri ve temsilleri saklar. `encoders.json` model manifestlerini bağlar.
- Yalnızca `comparison.json` içinde `status=scored` bulunan çalıştırmalar tamamlanmıştır. Eksik sınıf desteğinde karşılaştırma üretilmez. Hatalı denemelerde oluşturulan kayıtları koruyun.

İki test kök çifti ve aynı bölmenin tekrarlı tohumları genellenebilir bir performans tahmini sağlamaz. Bu deneyde bileşim testi, kontrol matrisi ve eşli bootstrap henüz yoktur.
