"""Test the flag on channels never used in training: AUROC with bootstrap CI, precision/recall, near-duplicate leakage check.

    python ml/tools/eval_heldout.py <model_dir> [--threshold 0.14]
The threshold must come from the calibration set, never from this test set.
"""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
import numpy as np
from eval_flag import flag_scores

V2 = Path(__file__).resolve().parents[1] / "data" / "processed" / "v2"
read = lambda n: [json.loads(l) for l in (V2 / f"{n}.jsonl").open(encoding="utf-8")]
def shingles(t):
    w = re.findall(r"\w+", t.lower()); return {" ".join(w[i:i + 5]) for i in range(max(1, len(w) - 4))}

def main():
    from sklearn.metrics import average_precision_score, roc_auc_score
    ap = argparse.ArgumentParser(); ap.add_argument("model"); ap.add_argument("--threshold", type=float, default=0.5); a = ap.parse_args()
    rows = read("telegram_heldout_test"); index = {}
    for i, r in enumerate(read("telegram_collected_train") + read("telegram_collected_calib")):
        for s in shingles(r["text"]): index.setdefault(s, set()).add(i)
    leak = []
    for r in rows:
        sh, hits = shingles(r["text"]), {}
        for s in sh:
            for i in index.get(s, ()): hits[i] = hits.get(i, 0) + 1
        leak.append(max(hits.values(), default=0) / len(sh) >= 0.5)
    keep = [r for r, l in zip(rows, leak) if not l]
    y = np.array([r["primary_label"] != 10 for r in keep]); s = flag_scores(a.model, keep)
    rng = np.random.default_rng(0); boots = []
    while len(boots) < 1000:
        i = rng.integers(0, len(y), len(y))
        if 0 < y[i].sum() < len(y): boots.append(roc_auc_score(y[i], s[i]))
    print(f"{a.model}: n={len(y)} positives={y.sum()} dropped_near_duplicates={sum(leak)} auroc={roc_auc_score(y, s):.3f} "
          f"CI95=[{np.quantile(boots, .025):.3f},{np.quantile(boots, .975):.3f}] ap={average_precision_score(y, s):.3f}")
    for t in dict.fromkeys((0.5, a.threshold)):
        f = s > t; tp = int((f & y).sum())
        print(f"  threshold {t}: flagged={f.sum()} correct={tp} precision={tp / max(f.sum(), 1):.2f} recall={tp / y.sum():.2f} false_alarm_rate={(f & ~y).sum() / (~y).sum():.3f}")

if __name__ == "__main__":
    main()
