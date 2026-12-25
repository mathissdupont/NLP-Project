# Audit count provenance

This corrects the wording of the technical closure merged in PR #44 at
`7f1df1b46897e065b045b0a149a2efa83d747e73`. The underlying audit baseline is
`3c4fc612990d1a4ae1f13b527cc2cd0c6a6e3c5e`. No experiment, fitting, extraction
or exploratory analysis was rerun for this correction: existing records were
counted and cross-checked. Historical results remain unchanged.

## D014: 1,025 evaluated conditions

The completed replay's `selection.json` contains 1,025 distinct
`(model, layer, feature, seed)` records, with no skipped conditions:

| Method | Calculation | Conditions | Input |
| --- | --- | ---: | --- |
| BERTurk, mBERT, XLM-R probes | 3 models × 13 levels × 5 targets × 5 solver seeds | 975 | Archived encoder vectors |
| Character n-gram | 5 targets × 5 solver seeds | 25 | Surface strings; training-only TF–IDF |
| Majority | 5 targets × 5 solver seeds | 25 | Real training labels |
| Total | | 1,025 | Mixed inputs, not 1,025 saved-vector fits |

Levels are 0–12; targets are `Number`, `Case`, `Possession`, `Person[psor]`,
`Number[psor]`; solver seeds are 13, 21, 42, 87, 101. Each encoder has 325
records. A condition is an evaluation-plan cell, not a count of C-grid optimizer
invocations or an independent experimental replication. Majority selects the
training label mode and does not fit a logistic classifier.

Public implementation: [condition loop and baseline branch](https://github.com/mathissdupont/NLP-Project/blob/3c4fc612990d1a4ae1f13b527cc2cd0c6a6e3c5e/src/turkish_morphology/probing/runner.py#L28).

## Exploratory slices: 375 rows, 100 undefined Macro-F1 values

These are the existing post-hoc outputs `exploratory-pooling-by-token-count.csv`,
`exploratory-case-specific-errors.csv` and `exploratory-scope.json`, produced by
the restricted local `exploratory_slices.py`. They are not tracked repository
artifacts. The receipt below identifies the exact files inspected, without
publishing their contents or local paths.

| Dataset | Prediction source / scenario | Cohorts | Slice rows | Undefined Macro-F1 |
| --- | --- | ---: | ---: | ---: |
| D014 | `archived_layer12_seed42` | 27 | 183 | 60 |
| D015 | `archived_primary` | 12 | 96 | 18 |
| D015 | `current_C1` | 2 | 16 | 4 |
| D015 | `diagnostic_C10` | 2 | 16 | 4 |
| BOUN development | `samet25_reproduction` | 6 | 48 | 10 |
| BOUN development | `current_C1` | 1 | 8 | 2 |
| BOUN development | `diagnostic_C10` | 1 | 8 | 2 |
| Total | | 51 | 375 | 100 |

A cohort is `(dataset, model, pooling, source, group, layer)`. D014 uses three
models, first/mean/last pooling at layer 12 and three evaluation groups
(`dev_real`, `test_real`, `test_nonce`). D015 uses the selected layers 2/5/1,
mean/last pooling and real/nonce test groups. BOUN uses the same selected layers
on the common development subset. Additional XLM-R last C=1/C=10 diagnostic
scenarios are kept distinct from the archived D015 and supplied BOUN reproduction
predictions; these are not recovered first-experiment BOUN outputs.

Each cohort is sliced into nonempty `all`, `single` (one subword), `multi`
(more than one), exact 2/3/4/5, and `6+` buckets. Empty buckets are omitted.
The 375 rows therefore overlap and must not be summed as independent examples.
All directions were retained; rows are not selected by favorable scores.

Each slice has six class rows in the companion CSV: 375 × 6 = 2,250. On all
375 keys, the listed unsupported labels equal exactly the classes with zero
gold support; support sums equal the slice size. Exactly 100 slices have at
least one missing gold class and a blank (undefined) `macro_f1`; the other
275 have a defined value. The six fixed labels are `Nom`, `Acc`, `Dat`, `Loc`,
`Abl`, `Gen`. Undefined values were not imputed as zero or averaged over fewer
classes. This agrees with the [fixed-inventory metric rule](https://github.com/mathissdupont/NLP-Project/blob/3c4fc612990d1a4ae1f13b527cc2cd0c6a6e3c5e/src/turkish_morphology/evaluation/metrics.py#L6).
These checks establish count consistency, not independent gold correctness,
causality, adjusted significance or new model performance.

## Restricted input receipt (SHA-256)

| Input | SHA-256 |
| --- | --- |
| D014 replay `selection.json` | `3044dcd391bde922d7e4649e3b61839f12ff6c74990c62dcd27e6b6a6c8e8a33` |
| `exploratory-pooling-by-token-count.csv` | `94fdf9a7d5efbd94e0a176c4efa8925fc87498abca9f6d1e8bdecf6efbf004bb` |
| `exploratory-case-specific-errors.csv` | `d54c63603d98a561ab3d6e83bf46582d3608fc9e0735b9575fc22e36a7039998` |
| `exploratory-scope.json` | `57d53e627fc0bd0dbc4210cc2be48cf50996e096a58cd794d9cefb2dfc5300bf` |
| Existing local generator `exploratory_slices.py` (not rerun) | `8d38022c8de2f0171644bd6d867a9eec59283eb7616ad36b14dd54419a3d22ed` |

The exploratory files also match their existing `REPORT_SHA256.json` receipt.
Hashes identify supplied records; they do not replace access to those records
or independently prove the experiment's origin. Full count verification requires
authorized local access to the restricted inputs; this is not a claim of
self-contained public end-to-end reproduction. No individual annotations,
observation IDs, predictions, embeddings or private numerical registry are
distributed with this note.

## Local recount without model packages

With authorized copies of the three aggregate inputs, run the following with
Python's standard library. It only reads files and checks counts and support.

```sh
python3 - selection.json exploratory-pooling-by-token-count.csv exploratory-case-specific-errors.csv <<'PY'
import csv, hashlib, json, sys
from collections import Counter, defaultdict
from pathlib import Path
expected = [
    '3044dcd391bde922d7e4649e3b61839f12ff6c74990c62dcd27e6b6a6c8e8a33',
    '94fdf9a7d5efbd94e0a176c4efa8925fc87498abca9f6d1e8bdecf6efbf004bb',
    'd54c63603d98a561ab3d6e83bf46582d3608fc9e0735b9575fc22e36a7039998',
]
paths = list(map(Path, sys.argv[1:]))
assert len(paths) == 3
assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths] == expected
plans = json.loads(paths[0].read_bytes())
assert len(plans) == 1025 and not any('skipped' in r for r in plans)
assert Counter(r['model'] for r in plans) == dict(
    berturk=325, mbert=325, xlmr=325, char_ngram=25, majority=25)
assert len({(r['model'], r['layer'], r['feature'], r['seed']) for r in plans}) == 1025
with paths[1].open(newline='') as stream:
    slices = list(csv.DictReader(stream))
with paths[2].open(newline='') as stream:
    classes = list(csv.DictReader(stream))
fields = ['dataset', 'model', 'pooling', 'source', 'group', 'layer', 'bucket']
key = lambda r: tuple(r[f] for f in fields)
assert len(slices) == len({key(r) for r in slices}) == 375
assert len(classes) == 2250
by_slice = defaultdict(list)
for row in classes:
    by_slice[key(row)].append(row)
assert set(by_slice) == {key(r) for r in slices}
undefined = 0
for row in slices:
    group = by_slice[key(row)]
    assert len(group) == 6 and {x['case'] for x in group} == {
        'Nom', 'Acc', 'Dat', 'Loc', 'Abl', 'Gen'}
    missing = {x['case'] for x in group if int(x['support']) == 0}
    assert missing == set(filter(None, row['unsupported'].split(';')))
    assert bool(missing) == (row['macro_f1'] == '')
    assert sum(int(x['support']) for x in group) == int(row['n'])
    undefined += bool(missing)
assert undefined == 100
print('Verified: 975 encoder + 25 character + 25 majority; 375 slices; 100 undefined')
PY
```
