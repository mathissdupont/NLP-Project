"""Fixed-inventory scores. Rows are gold classes, columns are predictions."""

from ..data.handoff import check_prediction_group


def classification_scores(labels, gold, predicted):
    index = {name: i for i, name in enumerate(labels)}
    if not labels or len(index) != len(labels) or None in index:
        raise ValueError("Expected unique applicable labels")
    matrix = [[0] * len(labels) for _ in labels]
    for actual, guess in zip(gold, predicted, strict=True):
        if actual not in index or guess not in index:
            raise ValueError("Label outside fixed inventory")
        matrix[index[actual]][index[guess]] += 1
    support = {name: sum(matrix[i]) for name, i in index.items()}
    n = sum(support.values())
    correct = 0
    f1 = {}
    for name, i in index.items():
        tp = matrix[i][i]
        correct += tp
        guesses = sum(row[i] for row in matrix)
        f1[name] = 2 * tp / (support[name] + guesses) if support[name] else None
    missing = [name for name in labels if not support[name]]
    return {
        "labels": labels, "n": n, "support": support, "confusion_matrix": matrix,
        "accuracy": correct / n if n else None, "per_class_f1": f1,
        "unsupported": missing, "macro_f1": None if missing else sum(f1.values()) / len(labels),
    }


def score_group(handoff, records, predictions, **plan):
    """Only score a complete ordered group against independent run metadata."""
    check_prediction_group(handoff, records, predictions, **plan)
    return classification_scores(
        handoff["tasks"][plan["feature"]]["labels"],
        [p["gold"] for p in predictions], [p["prediction"] for p in predictions],
    )
