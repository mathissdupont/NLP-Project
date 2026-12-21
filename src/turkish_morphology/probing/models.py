"""Pilot estimators with train-only transforms and real-development selection."""

from collections import Counter
from inspect import signature
import warnings

from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..evaluation.metrics import classification_scores


def majority(labels, train_y):
    counts = Counter(train_y)
    if not counts or counts.keys() - set(labels):
        raise ValueError("Expected training observations from the fixed inventory")
    return max(labels, key=lambda label: counts[label])


def select_classifier(train_x, train_y, dev_x, dev_y, labels, settings, seed, *,
                      character, character_analyzer="char"):
    """Choose the smallest C attaining the best dev macro-F1. Never refit on dev."""
    if set(train_y) != set(labels) or set(dev_y) != set(labels):
        raise ValueError("Incomplete training or real development support")
    best, best_score, best_c = None, -1, None
    search = []
    for c in sorted(settings["regularization_c"]):
        if character:
            transform = TfidfVectorizer(
                analyzer=character_analyzer, lowercase=False,
                ngram_range=(1, 1) if callable(character_analyzer) else
                tuple(settings.get("char_ngram_range", [1, 4])),
            )
        else:
            transform = StandardScaler()
        # Keep the protocol's inverse regularization grid on both sklearn APIs.
        penalty = {"alpha": 1 / c} if "alpha" in signature(LogisticRegression).parameters else {"C": c}
        estimator = make_pipeline(transform, LogisticRegression(
            **penalty, solver="lbfgs", max_iter=settings["max_iter"], random_state=seed,
        ))
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            try:
                estimator.fit(train_x, train_y)
            except ConvergenceWarning as exc:
                raise ValueError(f"Probe failed to converge at C={c}") from exc
        score = classification_scores(labels, dev_y, estimator.predict(dev_x))["macro_f1"]
        search.append({"c": c, "dev_real_macro_f1": score})
        if score > best_score:
            best, best_score, best_c = estimator, score, c
    return best, {"selected_c": best_c, "search": search}
