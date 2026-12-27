"""Re-check labels that were made from shortened text. Local only, outputs are git-ignored.

    python ml/tools/recheck_labels.py score --model ml/models/transformer_v2/best     # flag score for each old label
    python ml/tools/recheck_labels.py export --min-flag 0.3 --out ml/data/collection/batches/r   # blind, shuffled parts
"Old" = every labelled post that is not in a wide-text batch (d*.json, h*.json) and is longer than 125 characters.
Corrections are imported with batch_labelling.py; the newest label for a post wins and its queue is kept.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import labels_io as L  # noqa: E402

SCORES = L.COLLECTION / "scores_recheck.jsonl"
SHOWN = 125


def old_labels() -> list[dict]:
    wide = {p["uid"] for pat in ("d*.json", "h*.json", "r*.json") for f in (L.COLLECTION / "batches").glob(pat)
            if not f.name.endswith(".labels.json") for p in json.loads(f.read_text(encoding="utf-8"))}
    posts, out = L.load_posts(), []
    for (uid, _), e in L.current_labels("claude").items():
        if uid in posts and uid not in wide and len(posts[uid]["text"]) > SHOWN:
            out.append({**posts[uid], "_queue": e.get("queue", ""), "_old": e["label"]})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["count", "score", "export"])
    ap.add_argument("--model", default="ml/models/transformer_v2/best")
    ap.add_argument("--min-flag", type=float, default=0.3)
    ap.add_argument("--width", type=int, default=600)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    rows = old_labels()
    print(f"old labels: {len(rows)}, narrative {sum(r['_old'] != 10 for r in rows)}", file=sys.stderr)
    if a.cmd == "score":
        import torch
        torch.set_num_threads(max(1, torch.get_num_threads() - 2))
        from eval_flag import flag_scores
        have = {r["uid"] for r in L.read_jsonl(SCORES)}
        todo = sorted((r for r in rows if r["_old"] == 10 and r["uid"] not in have), key=lambda r: len(r["text"]))
        for s in range(0, len(todo), 1024):  # saved per chunk, resumable
            part = todo[s : s + 1024]
            for r, f in zip(part, flag_scores(a.model, part)):
                L.append_jsonl(SCORES, {"uid": r["uid"], "flag": round(float(f), 4)})
            print(f"{s + len(part)}/{len(todo)}", file=sys.stderr, flush=True)
    if a.cmd == "export":
        flag = {r["uid"]: r["flag"] for r in L.read_jsonl(SCORES)}
        pick = [r for r in rows if r["_old"] != 10 or flag.get(r["uid"], 0) >= a.min_flag]
        random.Random(7).shuffle(pick)
        for n, s in enumerate(range(0, len(pick), 150), 1):
            part = pick[s : s + 150]
            Path(f"{a.out}{n:02}.json").write_text(json.dumps(part, ensure_ascii=False), encoding="utf-8")
            Path(f"{a.out}{n:02}.txt").write_text(
                "\n".join(f"{i} {' '.join(r['text'].split())[: a.width]}" for i, r in enumerate(part)), encoding="utf-8")
        print(f"{len(pick)} posts exported ({sum(r['_old'] != 10 for r in pick)} narrative)")


if __name__ == "__main__":
    main()
