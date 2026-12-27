"""Export unlabelled posts as a compact numbered list, and import a labels file (for labelling in a chat with an assistant,
or in a spreadsheet, instead of the web app).

    python ml/tools/batch_labelling.py export --n 150 --mode mixed --out batch.json     # also prints a compact list
    python ml/tools/batch_labelling.py import batch.json labels.json --annotator claude

labels.json = {"<index>": <class>, ...} for the NON-benign posts only; every other post in the batch is imported as 10 (benign).
Use 0 for a post that is too unclear to label: it is left out.
Use a distinct --annotator for each labeller (a person, an LLM) so agreement can be measured.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import labels_io as L  # noqa: E402

# Channels reserved for the test set: never exported for training, never trained on (see build_collected_dataset.py).
HELDOUT = L.HELDOUT_CHANNELS


def export_scored(n: int, out: Path, width: int, scores: Path, skip: int) -> None:
    """Top-scored unlabelled posts from score_unlabeled.py (active learning). Tagged queue=scored: train only, never calibration."""
    posts = L.load_posts()
    done = {json.loads(l)["uid"] for l in L.LABELS.open(encoding="utf-8")} if L.LABELS.exists() else set()
    ranked = sorted((json.loads(l) for l in scores.open(encoding="utf-8")), key=lambda r: -r["flag"])
    chosen = [{**posts[r["uid"]], "_queue": "scored", "_flag": r["flag"]} for r in ranked if r["uid"] in posts and r["uid"] not in done and posts[r["uid"]]["channel"] not in HELDOUT][skip : skip + n]
    out.write_text(json.dumps(chosen, ensure_ascii=False), encoding="utf-8")
    for i, p in enumerate(chosen):
        print(i, re.sub(r"\s+", " ", p["text"])[:width])
    print(f"\n{len(chosen)} posts written to {out} (flag {chosen[0]['_flag']:.2f}..{chosen[-1]['_flag']:.2f})", file=sys.stderr)


def export(n: int, mode: str, out: Path, annotator: str, width: int, channels: set[str] | None = None) -> None:
    posts = L.load_posts()
    heldout = mode == "heldout"
    if heldout:  # uniform sample of the reserved channels
        mode, channels = "random", set(HELDOUT)
    else:
        posts = {u: p for u, p in posts.items() if p.get("channel") not in HELDOUT}
    if channels:
        posts = {u: p for u, p in posts.items() if p.get("channel") in channels}
    rng, chosen = random.Random(), []
    while len(chosen) < n:
        p = L.pick_next(posts, annotator, mode, rng)
        if p is None:
            break
        posts.pop(p["uid"])  # do not pick it twice in this batch
        if channels:
            p = {**p, "_queue": "heldout" if heldout else "channel"}  # biased sample: train only, never calibration
        chosen.append(p)
    out.write_text(json.dumps(chosen, ensure_ascii=False), encoding="utf-8")
    for i, p in enumerate(chosen):
        print(i, re.sub(r"\s+", " ", p["text"])[:width])
    print(f"\n{len(chosen)} posts written to {out}", file=sys.stderr)


def import_(batch: Path, labels: Path, annotator: str) -> None:
    posts = json.loads(batch.read_text(encoding="utf-8"))
    pos = {int(k): int(v) for k, v in json.loads(labels.read_text(encoding="utf-8")).items()}
    bad = [v for v in pos.values() if v and v not in L.CATEGORIES]
    if bad:
        sys.exit(f"Unknown classes: {bad}")
    kept = [(p, pos.get(i, 10)) for i, p in enumerate(posts) if pos.get(i, 10)]
    for p, label in kept:
        L.record_label(p["uid"], label, annotator, p.get("_queue", ""))
    benign = sum(label == 10 for _, label in kept)
    print(f"imported {len(kept)} labels ({len(kept) - benign} narrative, {benign} benign) for annotator '{annotator}'; {len(posts) - len(kept)} unclear, left out")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--n", type=int, default=150)
    e.add_argument("--mode", default="mixed", choices=["mixed", "priority", "random", "heldout"])
    e.add_argument("--out", default="batch.json")
    e.add_argument("--annotator", default="claude")
    e.add_argument("--width", type=int, default=125)
    e.add_argument("--scores", default="", help="scores.jsonl from score_unlabeled.py: export the top-scored unlabelled posts")
    e.add_argument("--skip", type=int, default=0, help="with --scores: skip this many top-ranked posts first")
    e.add_argument("--channels", default="", help="comma-separated channel names; tagged queue=channel (train only)")
    i = sub.add_parser("import")
    i.add_argument("batch")
    i.add_argument("labels")
    i.add_argument("--annotator", required=True)
    a = ap.parse_args()
    if a.cmd == "export" and a.scores:
        export_scored(a.n, Path(a.out), a.width, Path(a.scores), a.skip)
    elif a.cmd == "export":
        export(a.n, a.mode, Path(a.out), a.annotator, a.width, {c for c in a.channels.split(",") if c} or None)
    else:
        import_(Path(a.batch), Path(a.labels), a.annotator)


if __name__ == "__main__":
    main()
