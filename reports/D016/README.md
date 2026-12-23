# D016 · Test set, statistical checks and handoff

[Paper](../../paper/verified/main.pdf) · [Türkçe sunum](../../presentation/D016-Sunum.pdf) · [Kaynak denetimi](../../paper/verified/Turkce-Denetim.pdf) · [Local plan](plan.md)

## What changed

The [plan](plan.md) was recorded in local commit 964fae3 after the development analysis and before downloading the test file. This was an internal record. The corpus is [UD Turkish BOUN](https://universaldependencies.org/treebanks/tr_boun/), by the treebank contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), revision 09521f40. We filtered to isolated alphabetic nouns with known case. The raw files remain local. We used a fixed trained classifier for each setting. This evaluation does not establish independence from the encoders' pretraining data.

| Evidence | Source and computation |
| --- | --- |
| Table I, layer and pooling plots | D014 run 20261221T150517354489Z-24a78dd6. [Pilot instructions](../../docs/D014.md), [profiles](../D014/profiles.csv), [selected gap and seed SD](../D014/paired.csv). [All 205 task/model/layer summaries](pilot-layers.csv) average five seeds, including embedding layer 0. Class counts per split are in results.json under pilot_support. The observed solver SD is zero across the selected pilot gaps. |
| Tables II–III, grouped pilot figures | [Six-fold instructions](../../paper/ieee/README.md), reports/D015/{crossfit,conditional,endings,budget}.json. Only the D014 paired pilot uses 2,000 draws. |
| Table IV, suffix and exposure figures | [D015 instructions](../../paper/expanded/README.md), private run d015-short-v1 and [aggregates](../D015/exploratory.json). [Errors by suffix count, vowel group and tokenizer piece count](slices.csv) include both sides. The paired plot uses results.json under paired. Each point averages 120 within-family F1 differences. Each interval keeps the two sides together. |
| Table V | [Development analysis](../../paper/verified/README.md), transfer.json and diagnostic.json, seed 42. |
| Table VI | [Test and paired results](results.json). The identical nine settings were checked against D015 predictions. The main contrast pools counts over held-out sentences. The two sensitivity subsets separately exclude exact lemma matches and exact surface matches. The latter compares against all annotated BOUN development forms plus real D015 fitting and development forms. |
| Balanced diagnostic | 851 tokens from 66 ambiguous endings. SHA-256 orders the tokens within ending and case. Accuracy is 415/851 for the edge classifier, 686/851 for mean BERTurk. The two-letter ceiling is 421/851. The selected subset overlaps the full test and does not constitute another replication. |
| Slides | presentation/d016.py reads the D015 and D016 aggregates. Notes are embedded in PowerPoint. The figures in the slides are rounded. |

## Reproduction

Run from repository root. To build the article from the included figure files, use IEEEtran and compile paper/verified/main.tex twice or run Tectonic. To regenerate the test table, paired figure and slides, install ReportLab and python-pptx, then run the following with Windows Segoe UI and Georgia available for the slides.

~~~powershell
python paper/verified/holdout_fig.py
python presentation/d016.py
tectonic paper/verified/main.tex
~~~

For a private rerun follow the D014 and D015 instructions above first. Use Python 3.12 and requirements/matrix-windows-py312.txt, the exact cached checkpoints and the private records for the project. The code checks the immutable run inputs and reads the historical run paths. Use fresh private paths for output. The two corpus files must have their original bytes. This is a reproduction of locked results. Do not reuse this test to tune another model.

~~~powershell
$env:PYTHONPATH = "src"
$env:PYTHONUTF8 = "1"
$env:HF_HOME = (Resolve-Path .cache/hf).Path
$env:HF_HUB_OFFLINE = "1"
$env:OMP_NUM_THREADS = "4"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$url = (Get-Content -Raw configs/publication.json | ConvertFrom-Json).boun.url
curl.exe -fsSL $url.Replace("ud-train","ud-dev") -o .cache/tr_boun-ud-dev.conllu
curl.exe -fsSL $url.Replace("ud-train","ud-test") -o .cache/tr_boun-ud-test.conllu
python -B paper/verified/holdout.py .cache/reproduction-pred.json
python -B paper/verified/analysis16.py .cache/reproduction-pred.json .cache/reproduction
python -B -m unittest discover -s tests
~~~

Compare results.json, pilot-layers.csv and slices.csv with this directory. No private exports, tokens, vectors, individual predictions or errors-private.csv may be included in the public package. The review examples are selected as the first occurrence per model, side and confusion type. They do not estimate error frequencies.

## Ekip kontrolü

| İş | Hazır olan | Açık kalan |
| --- | --- | --- |
| #13 | Pilot veri kimliği, maliyetler, doğrulamalar ve tekrar komutları D014 kaydında. | Bir ekip üyesinin bağımsız tekrarı ve ortak değerlendirme. |
| #19 | Kök çifti belirsizliği, tohum karşılaştırması, katman ve hata tabloları. | #18 bağımlılığı ve örneklerin Halil ile Fatmanur tarafından incelenmesi. |
| #22 | Yöntem, ölçütler, sonuçlar, koşul farkları ve sınırlılıklar. | #19 sonrası Halil'in etiket ve yorum kontrolü. |
| #23 | Derlenmiş makale, yeniden üretim komutları, sunum ve katkı kaydı. | #20–22, ekip çapraz okuması, bağımsız tekrar ve yazarlık teyidi. |

Halil, hata örneklerindeki hâl ve ek yorumlarını inceler. Fatmanur, aynı örneklerin alt sözcük sayılarını ve model farklarını kontrol eder. Samet, farklı görüşleri kaydeder ve kendi yazmadığı bölümleri inceler. İnceleme tamamlandığında sürüm, kontrol eden kişi, tarih, varsa uyuşmazlık ve çözüm kayda geçirilir. Bu aşamada bağımsız insan onayı kaydedilmedi.
