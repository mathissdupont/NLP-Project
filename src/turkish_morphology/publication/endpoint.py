"""Prospective paired test statistic for a separately verified frozen evaluation."""
from collections import Counter, defaultdict
from statistics import mean, stdev

from ..data.nominal import CASES
from ..evaluation.metrics import classification_scores


def case_gap(test_records, predictions, expected_pairs):
    """Consume only the six-class case predictions keyed by example ID."""
    from scipy.stats import t

    expected = set(expected_pairs)
    if len(expected) != 120:
        raise ValueError("Expected the 120 designated test families")
    grouped = defaultdict(dict)
    seen = set()
    for row in test_records:
        i = row["id"]
        family, side = row["pair_id"], row["root_type"]
        key = tuple(row["morphemes"])
        cell = grouped[family, side]
        if (row["split"] != "test" or family not in expected or side not in {"real", "nonce"}
                or i in seen or i not in predictions or key in cell):
            raise ValueError("Unexpected or missing item")
        seen.add(i)
        cell[key] = (row["features"]["Case"], predictions[i])
    if seen != set(predictions):
        raise ValueError("Unexpected predictions")
    diffs = []
    reference = None
    for family in sorted(expected):
        scores = []
        for side in ("real", "nonce"):
            cell = grouped[family, side]
            labels = {k: v[0] for k, v in cell.items()}
            if Counter(labels.values()) != {c: 5 for c in CASES}:
                raise ValueError("Incomplete six-case panel")
            if reference is None:
                reference = labels
            if labels != reference:
                raise ValueError("Unequal panels")
            gold, pred = zip(*cell.values())
            scores.append(classification_scores(CASES, gold, pred)["macro_f1"])
        diffs.append(scores[0]-scores[1])
    delta, sd = mean(diffs), stdev(diffs)
    n = len(diffs)
    result = dict(n=n, gap=delta, sd=sd, ci95=None, p_two_sided=None)
    if sd:
        se = sd / n**.5
        width = float(t.isf(.025, n-1))*se
        result.update(ci95=[delta-width, delta+width],
                      p_two_sided=float(2*t.sf(abs(delta)/se, n-1)))
    return result
