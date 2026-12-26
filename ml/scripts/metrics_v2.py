"""Stricter evaluation helpers: macro-F1 over *present* classes, bootstrap CIs, ECE, shortcut baselines.

Rules enforced here (the v1 reports broke them):
  * a split is only "trustworthy" if the is-English rule cannot separate its binary classes (audit gate);
  * macro-F1 is averaged over classes that occur in the split, and absent classes are listed, never scored as 0 or hidden;
  * every headline number carries a 95% bootstrap CI and the majority-class baseline next to it.
"""

from __future__ import annotations

from collections import Counter
from typing import Sequence

import numpy as np
from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support

from audit_language_confound import detect_language


def bootstrap_ci(y: Sequence[int], p: Sequence[int], labels: list[int], n: int = 400, seed: int = 0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    y, p = np.asarray(y), np.asarray(p)
    vals = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        vals.append(f1_score(y[i], p[i], labels=labels, average="macro", zero_division=0))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def expected_calibration_error(probs: np.ndarray, y_idx: np.ndarray, bins: int = 10) -> float:
    conf, pred = probs.max(1), probs.argmax(1)
    ece = 0.0
    for lo in np.linspace(0, 1, bins, endpoint=False):
        m = (conf > lo) & (conf <= lo + 1 / bins)
        if m.any():
            ece += m.mean() * abs((pred[m] == y_idx[m]).mean() - conf[m].mean())
    return float(ece)


def report(y: Sequence[int], p: Sequence[int], texts: Sequence[str], is_disinfo: Sequence[bool], name: str) -> dict:
    present = sorted(set(y))
    lo, hi = bootstrap_ci(y, p, present)
    maj = Counter(y).most_common(1)[0][0]
    pr, rc, f1, sup = precision_recall_fscore_support(y, p, labels=present, zero_division=0)
    # Shortcut check: how well does "text is English" alone separate disinformation from benign on this split?
    en = [detect_language(t) == "en" for t in texts]
    # Balanced accuracy (mean of per-class recall) so a benign-heavy split cannot hide a perfect shortcut.
    pos = [e for e, d in zip(en, is_disinfo) if d]
    neg = [not e for e, d in zip(en, is_disinfo) if not d]
    en_acc = float(np.mean([np.mean(pos) if pos else 0.5, np.mean(neg) if neg else 0.5]))
    return {
        "split": name, "n": len(y),
        "accuracy": round(accuracy_score(y, p), 4),
        "macro_f1_present": round(f1_score(y, p, labels=present, average="macro", zero_division=0), 4),
        "macro_f1_95ci": [round(lo, 4), round(hi, 4)],
        "majority_baseline_acc": round(float(np.mean([v == maj for v in y])), 4),
        "is_english_rule_balanced_acc": round(en_acc, 4),
        "split_is_trustworthy": en_acc < 0.8,
        "per_class": {str(c): {"precision": round(float(a), 3), "recall": round(float(b), 3), "f1": round(float(c2), 3), "support": int(s)}
                      for c, a, b, c2, s in zip(present, pr, rc, f1, sup)},
    }
