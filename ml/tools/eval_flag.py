"""Flag metrics (1 - P(benign)) of one or more fine-tuned models on labelled held-out sets. Local, CPU.

    python ml/tools/eval_flag.py ml/models/transformer_v2/best ml/models/transformer_v2_run1/best
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from text_clean import clean_telegram_text  # noqa: E402

def clean_text(t): return re.sub(r"\s+", " ", re.sub(r"https?://\S+|t\.me/\S+|@\w+", " ", t)).strip()

def load(p):
    return [json.loads(l) for l in (ROOT / "colab_upload" / "files" / p).open(encoding="utf-8")]

def flag_scores(model_dir, rows):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    meta = json.loads((Path(model_dir) / "scamguard_meta.json").read_text(encoding="utf-8"))
    ben = meta["labels"].index(10)
    tok = AutoTokenizer.from_pretrained(model_dir); m = AutoModelForSequenceClassification.from_pretrained(model_dir).eval()
    texts = [clean_text(clean_telegram_text(r["text"])) for r in rows]
    order = sorted(range(len(rows)), key=lambda i: len(texts[i])); out = np.zeros(len(rows))
    with torch.no_grad():
        for s in range(0, len(order), 32):
            idx = order[s:s + 32]
            enc = tok([texts[i] for i in idx], truncation=True, padding=True, max_length=meta["max_len"], return_tensors="pt")
            pr = torch.softmax(m(**enc).logits, -1)[:, ben]
            for j, i in enumerate(idx): out[i] = 1 - float(pr[j])
    return out

def main():
    from sklearn.metrics import roc_auc_score, average_precision_score
    sets = {"calib(802)": load("telegram_collected_calib.jsonl"), "blind150": load("telegram_llm_labeled_150.jsonl")}
    for name, rows in sets.items(): print(name, len(rows), "positives", sum(r["primary_label"] != 10 for r in rows), file=sys.stderr)
    both = sets["calib(802)"] + sets["blind150"]
    for md in sys.argv[1:]:
        sc = {k: flag_scores(md, r) for k, r in sets.items()}
        sc["calib+blind"] = np.concatenate([sc["calib(802)"], sc["blind150"]])
        sets_all = {**sets, "calib+blind": both}
        print(f"\n== {md}")
        thr5 = None
        for k, rows in sets_all.items():
            y = np.array([r["primary_label"] != 10 for r in rows]); s = sc[k]
            if k == "calib(802)":  # threshold from benign calibration posts: at most 5% false flags
                thr5 = float(np.quantile(s[~y], 0.95))
            line = f"{k:12} n={len(y)} pos={y.sum()} auroc={roc_auc_score(y, s):.3f} ap={average_precision_score(y, s):.3f}"
            for t, lab in ((0.5, "thr0.5"), (thr5, "thr@5%FP(calib)")):
                f = s > t
                line += f" | {lab}={t:.2f}: flagged={f.sum()} tp={(f & y).sum()} recall={(f & y).sum() / max(y.sum(), 1):.2f} prec={(f & y).sum() / max(f.sum(), 1):.2f}"
            print(line)

if __name__ == "__main__":
    main()
