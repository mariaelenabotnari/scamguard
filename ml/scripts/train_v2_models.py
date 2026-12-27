"""Trains and honestly compares CPU-friendly models on dataset v2.

Models: char+word TF-IDF/LR, frozen multilingual MiniLM embeddings/LR, and their probability average.
Output: ml/reports/v2_model_comparison.json and ml/models/v2/*.joblib (git-ignored).
Usage: python ml/scripts/train_v2_models.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from metrics_v2 import expected_calibration_error, report  # noqa: E402

D = ROOT / "data" / "processed" / "v2"
ENCODER = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def load(n: str) -> list[dict]:
    p = D / f"{n}.jsonl"
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()] if p.exists() else []


def main() -> None:
    from sentence_transformers import SentenceTransformer

    data = {n: load(n) for n in ("train", "val", "test", "gold", "telegram_labeled_400")}
    labels = sorted({r["primary_label"] for r in data["train"]})
    l2i = {l: i for i, l in enumerate(labels)}
    tx = {n: [r["text"] for r in rows] for n, rows in data.items()}
    ytr = np.array([l2i[r["primary_label"]] for r in data["train"]])

    word = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, max_features=60000)
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=3, sublinear_tf=True, max_features=120000)
    feats = lambda t, fit=False: hstack([(word.fit_transform if fit else word.transform)(t), (char.fit_transform if fit else char.transform)(t)]).tocsr()  # noqa: E731
    Xtr = feats(tx["train"], fit=True)
    tfidf = LogisticRegression(max_iter=2000, C=8, class_weight="balanced").fit(Xtr, ytr)

    enc = SentenceTransformer(ENCODER)
    emb = {n: enc.encode(t, batch_size=64, show_progress_bar=False, normalize_embeddings=True) for n, t in tx.items() if t}
    dense = LogisticRegression(max_iter=3000, C=4, class_weight="balanced").fit(emb["train"], ytr)

    out: dict = {"labels": labels, "train_rows": len(data["train"]), "models": {}}
    for name, probs_fn in {
        "tfidf_lr": lambda n: tfidf.predict_proba(feats(tx[n])),
        "minilm_frozen_lr": lambda n: dense.predict_proba(emb[n]),
        "ensemble_avg": lambda n: 0.5 * tfidf.predict_proba(feats(tx[n])) + 0.5 * dense.predict_proba(emb[n]),
    }.items():
        out["models"][name] = {}
        for n in ("val", "test", "gold", "telegram_labeled_400"):
            if not data[n]:
                continue
            probs = probs_fn(n)
            pred = [labels[i] for i in probs.argmax(1)]
            y = [r["primary_label"] for r in data[n]]
            rep = report(y, pred, tx[n], [bool(r.get("is_disinformation")) for r in data[n]], n)
            known = [i for i, v in enumerate(y) if v in l2i]
            rep["ece"] = round(expected_calibration_error(probs[known], np.array([l2i[y[i]] for i in known])), 4)
            out["models"][name][n] = rep
            print(f"{name:18s} {n:22s} macroF1={rep['macro_f1_present']:.3f} {rep['macro_f1_95ci']} acc={rep['accuracy']:.3f} trustworthy={rep['split_is_trustworthy']}")
    (ROOT / "models" / "v2").mkdir(parents=True, exist_ok=True)
    joblib.dump({"tfidf": tfidf, "word": word, "char": char, "dense": dense, "labels": labels, "encoder": ENCODER}, ROOT / "models" / "v2" / "tfidf_minilm_v2.joblib")
    (ROOT / "reports" / "v2_model_comparison.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
