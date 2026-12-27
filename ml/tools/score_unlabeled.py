"""Score collected posts with the fine-tuned flag model and write a ranked list for labelling (active learning).

    python ml/tools/score_unlabeled.py --model ml/models/transformer_v2/best --out ml/data/collection/scores.jsonl
    python ml/tools/batch_labelling.py export --n 300 --mode scored      # top-scored unlabelled posts, queue=scored

flag score = 1 - P(benign). Posts already labelled are skipped. Output is local and git-ignored.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import labels_io as L  # noqa: E402
from text_clean import clean_telegram_text  # noqa: E402


def clean_text(t: str) -> str:  # identical to the training notebook
    return re.sub(r"\s+", " ", re.sub(r"https?://\S+|t\.me/\S+|@\w+", " ", t)).strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", default=str(L.COLLECTION / "scores.jsonl"))
    ap.add_argument("--bs", type=int, default=32)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--channels", default="", help="comma-separated; default all except the reserved test channels")
    a = ap.parse_args()

    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    meta = json.loads((Path(a.model) / "scamguard_meta.json").read_text(encoding="utf-8"))
    labels, maxlen = meta["labels"], meta["max_len"]
    ben = labels.index(10)
    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForSequenceClassification.from_pretrained(a.model).eval()
    torch.set_num_threads(max(1, torch.get_num_threads() - 2))  # leave the machine usable

    done = {json.loads(l)["uid"] for l in L.LABELS.open(encoding="utf-8")} if L.LABELS.exists() else set()
    part = Path(a.out + ".part")  # finished batches; an interrupted run resumes from here
    prev = [r for r in L.read_jsonl(part) if r["model"] == a.model]
    done |= {r["uid"] for r in prev}
    only = {c.strip().lower() for c in a.channels.split(",") if c.strip()}
    posts = [p for u, p in L.load_posts().items() if u not in done and p["channel"].lower() not in L.HELDOUT_CHANNELS
             and (not only or p["channel"].lower() in only)]
    if a.limit:
        posts = posts[: a.limit]
    texts = [clean_text(clean_telegram_text(p["text"])) for p in posts]
    order = sorted(range(len(posts)), key=lambda i: len(texts[i]))  # similar lengths per batch = much faster on CPU
    print(f"scoring {len(posts)} unlabelled posts", file=sys.stderr)
    t0 = time.time()
    with torch.no_grad(), part.open("a" if prev else "w", encoding="utf-8") as fh:
        for s in range(0, len(order), a.bs):
            idx = order[s : s + a.bs]
            enc = tok([texts[i] for i in idx], truncation=True, padding=True, max_length=maxlen, return_tensors="pt")
            pr = torch.softmax(model(**enc).logits, -1)
            for j, i in enumerate(idx):
                row = {"uid": posts[i]["uid"], "channel": posts[i]["channel"], "flag": round(float(1 - pr[j, ben]), 4),
                       "group": int(labels[int(pr[j].argmax())])}
                prev.append(row)
                fh.write(json.dumps({**row, "model": a.model}) + "\n")
            fh.flush()
            if (s // a.bs) % 20 == 0:
                print(f"  {s + len(idx)}/{len(order)}  {time.time() - t0:.0f}s", file=sys.stderr, flush=True)
    with open(a.out, "w", encoding="utf-8") as f:
        for r in prev:
            f.write(json.dumps({k: r[k] for k in ("uid", "channel", "flag", "group")}) + "\n")
    part.unlink()
    print(f"wrote {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
