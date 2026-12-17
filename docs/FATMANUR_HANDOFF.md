# Fatmanur görev teslimi · 2026-12-17

Çalışma dalı: `models/8-token-alignment`. Güncel `origin/main`
`5960259c7a7f4b3d506e423b72f0eb7365f0210f` üzerine hazırlanmıştır. Bu belge
Codex'in Fatmanur'un iş paketine yaptığı yardımı kaydeder; bağımsız insan
incelemesi veya veri onayı değildir. GitHub issue açıklamaları ve durumları
2026-12-17'de okunmuştur. Bu teslim #8 ve #15 için inceleme adayıdır;
issue kapanışı PR inceleme ve merge akışına bağlıdır.

## Görev durumu

| İş | Bu teslim | Kalan gerçek bağımlılık |
| --- | --- | --- |
| [#7 Ortam](https://github.com/mathissdupont/NLP-Project/issues/7) | GitHub'da önceden kapanmış; tarihsel raporlar korunuyor | Aralık doğrulaması aşağıdaki yeni ortamda yapıldı |
| [#8 Temsil çıkarımı](https://github.com/mathissdupont/NLP-Project/issues/8) | Kod, hizalama/pooling testleri, gerçek BERTurk fixture çıktısı ve probe cache dışa aktarımı hazır | Samet'in çapraz incelemesi |
| [#15 Literatür](https://github.com/mathissdupont/NLP-Project/issues/15) | Dört birincil makale için kesin bölüm/sayfa notları, karşılaştırma sınırlamaları ve BibTeX hazır | İnsan okuması ve bilimsel inceleme |
| [#9 Pilot cache](https://github.com/mathissdupont/NLP-Project/issues/9) | Onaylı prepared-run için cache üretim ve teslim yolu hazır | #6: iki bağımsız incelemeyi geçmiş, sürümü ve splitleri dondurulmuş gerçek pilot |
| [#18 Ana deneyler](https://github.com/mathissdupont/NLP-Project/issues/18) | Ortak çıkarıcı farklı model/pooling configlerini destekliyor | #17: dondurulmuş ana veri/holdoutlar ve pilot entegrasyonu; kontrol deneyleri henüz çalıştırılmadı |
| [#21 Makale yöntemi](https://github.com/mathissdupont/NLP-Project/issues/21) | Model commitleri, dondurulmuş çıkarım, hizalama, pooling, cache ve confound yöntem taslağı yazıldı | #18 çıktılarıyla gerçek fragmentation/exclusion/compute tabloları ve Samet'in incelemesi |

Ekip arkadaşlarının açık işleri tamamlanmış sayılmadı. Bugünkü ana dal veri
üretim/inceleme/split araçlarını ve probing kodunu içeriyor; onaylı pilot veya
ana deney dosyası teslimi bunlardan ayrı. Örnekler üzerindeki başarılı çıkarım
#9 veya #18'in tamamlandığı anlamına gelmez.

## Çalıştırılmış doğrulama

Yeni ortam: `/private/tmp/nlp-fatmanur-verify`. Paket sürümleri
[extraction-macos-arm64-py312-20261217.txt](../requirements/extraction-macos-arm64-py312-20261217.txt)
içindedir. Eski `.venv-ml` altındaki `.pth` ve bazı paket dosyaları macOS
`dataless` bayrağı taşıdığından importlar takıldı; o denemeler başarılı
sayılmadı. Geçici ortam dışarıdan paket indirilerek sıfırdan kuruldu. Model
ağırlıkları ise mevcut sabit commitli Hub cache'inden, çevrimdışı yüklendi.

Komutlar repo kökünden:

```sh
PYTHONPATH=src /private/tmp/nlp-fatmanur-verify/bin/python -B -m unittest discover -s tests -v
PYTHONPATH=src /private/tmp/nlp-fatmanur-verify/bin/python -B -m unittest discover -s tests_ml -v
PYTHONPATH=src /private/tmp/nlp-fatmanur-verify/bin/python -B -m turkish_morphology check-config configs/pilot.toml
PYTHONPATH=src /private/tmp/nlp-fatmanur-verify/bin/python -B -m turkish_morphology validate-data data/examples/nominal.jsonl
/private/tmp/nlp-fatmanur-verify/bin/python -m pip check
git diff --check
```

Sonuç: **76 repository testi ve 7 isteğe bağlı ML testi geçti; atlanan test yok.**
Config ve staging veri doğrulaması başarılı, pip bağımlılıkları tutarlı.
ML testleri altın değerlerle mean/first/last pooling, batching/ID sırası,
gradyanssız donmuş model, unknown/truncation dışlamaları, nonfinite durum,
cache bozulması ve staging/release sınırını denetler. Prepared-run entegrasyon
testi gerçek `probing.inputs.load_cache` tüketicisine 13 katman verir; nonce
train audit satırlarının dışarıda kaldığını ve eşli dışlamayı doğrular.
CLI yardım komutunun torch/transformers/numpy/sklearn import etmediği de
kontrol edilmiştir. LaTeX derleyicisi bulunmadığından PDF derlenmemiştir.

## Gerçek BERTurk fixture çalıştırması

```sh
PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false \
  /private/tmp/nlp-fatmanur-verify/bin/python -B -m turkish_morphology.representations \
  --config configs/pilot.toml --dataset data/examples/nominal.jsonl \
  --model berturk --device cpu --staging \
  --output results/runs/issue-8-berturk-cpu-20261217
PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false \
  /private/tmp/nlp-fatmanur-verify/bin/python -B tests_ml/smoke_pretrained.py \
  results/runs/issue-8-berturk-cpu-20261217 \
  --report results/runs/issue-8-berturk-cpu-20261217/pretrained-audit.json
```

Yeniden çalıştırmada her iki çıktı yolu yeni olmalıdır. Model ve tokenizer:
`dbmdz/bert-base-turkish-cased`, commit
`b6e1de16c983e0f2c70664591ea3f22810072608`. Gerçek sınıflar `BertModel` ve
`BertTokenizer`; tokenizer `is_fast` koşulunu sağlamıştır. Yükleme çıktısında
yalnızca kullanılmayan pretraining-head `cls.*` anahtarları unexpected olarak
listelendi. Encoder tabanı için eksik ağırlık raporlanmadı.

| Alan | Ölçülen değer |
| --- | --- |
| Cihaz | CPU; macOS 27.2.1 arm64, 8 mantıksal CPU |
| Veri | İki illustrative, unassigned, incelemesi/screening'i bekleyen örnek |
| Cache | `completed`, `research_ready=false`, float32 `[2, 13, 768]` |
| Katmanlar | Embedding çıktısı 0; Transformer blokları 1–12 |
| Parçalanma | `göllerimizden`: 2; `zöplerimizden`: 5 hedef token |
| Unknown / dışlanan | 0 / 0; özel tokenler ve padding pooling dışında |
| Tokenizer/model yükleme | 2.4583 s |
| Tokenizasyon/çıkarım/denetim | 0.9512 s |
| Toplam | 5.1394 s |
| Process peak RSS | 675168256 byte; süreç ömrü boyunca high-water mark |
| Mean/first/last bağımsız referans farkı | Her biri için maksimum mutlak fark 0.0 |
| Parametreler | Tümü frozen; tüm gradyanlar yok; eval modu |

Tek çalıştırma donanım karşılaştırması veya ana veri maliyet tahmini değildir.
Sandbox `sysctl` ile çip/RAM sorgusunu engelledi; bu alanlar unavailable olarak
kaydedildi. MPS built=True, available=False bulundu; yeni GPU çıkarımı
iddia edilmiyor. mBERT ve XLM-R için yeni çıkarım yapılmadı.

SHA-256 kanıtları:

- `vectors.npy`: `b59e6a8d533e7b847f4bfe4a8955b2281dac7e07710cbe29c56e35e5959ec322`
- `manifest.json`: `7a0213e7643dbf1be30a3475db8d8fedf9379b3c6aca4725eda292c8db7a9447`
- Bütün model state tensorlarının işlem öncesi/sonrası ortak hash'i:
  `cba72978ff7e96854f0eba20b5f39ca6b1f954be044bc7c1ba0efb28abd12d17`

Yerel `manifest.json`, `examples.json`, vektörler ve `pretrained-audit.json`
`results/runs/issue-8-berturk-cpu-20261217/` altındadır ve Git tarafından ignore
edilir. Bu özet ham tensorların bağımsız incelemesinin yerini tutmaz. Test
girdileri, ortam snapshot'ı ve çalıştırılabilir audit kodu repoda mevcuttur.

## Sonraki veri tesliminde çalıştırılacak yol

Onaylı pilot geldiğinde [extractor README](../src/turkish_morphology/representations/README.md#prepared-pilot--samets-probe-interface)
içindeki `prepare-run → --prepared-run → probe --cache` komutları kullanılabilir.
Bu yol henüz gerçek pilotla çalıştırılmadı. Cache sürümü başına yeni dizin
kullanın; tüm veri/config/source/handoff hashleri aynı kalmalı. Gerçek pilot
çıktısında örnek sayısı, eşli dışlamalar, support ve depolama erişimi Samet'le
kontrol edilmeden #9 kapatılmamalıdır. Ana deney/sonuçlar gelmeden yöntem
taslağı nihai makale veya tamamlanmış #21 olarak sunulmamalıdır.
