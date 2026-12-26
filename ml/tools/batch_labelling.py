"""Export unlabelled posts as a compact numbered list, and import a labels file (for labelling in a chat with an assistant,
or in a spreadsheet, instead of the web app).

    python ml/tools/batch_labelling.py export --n 150 --mode mixed --out batch.json     # also prints a compact list
    python ml/tools/batch_labelling.py import batch.json labels.json --annotator claude

labels.json = {"<index>": <class>, ...} for the NON-benign posts only; every other post in the batch is imported as 10 (benign).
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


def export(n: int, mode: str, out: Path, annotator: str, width: int) -> None:
    posts = L.load_posts()
    rng, chosen = random.Random(), []
    while len(chosen) < n:
        p = L.pick_next(posts, annotator, mode, rng)
        if p is None:
            break
        posts.pop(p["uid"])  # do not pick it twice in this batch
        chosen.append(p)
    out.write_text(json.dumps(chosen, ensure_ascii=False), encoding="utf-8")
    for i, p in enumerate(chosen):
        print(i, re.sub(r"\s+", " ", p["text"])[:width])
    print(f"\n{len(chosen)} posts written to {out}", file=sys.stderr)


def import_(batch: Path, labels: Path, annotator: str) -> None:
    posts = json.loads(batch.read_text(encoding="utf-8"))
    pos = {int(k): int(v) for k, v in json.loads(labels.read_text(encoding="utf-8")).items()}
    bad = [v for v in pos.values() if v not in L.CATEGORIES]
    if bad:
        sys.exit(f"Unknown classes: {bad}")
    for i, p in enumerate(posts):
        L.record_label(p["uid"], pos.get(i, 10), annotator, p.get("_queue", ""))
    print(f"imported {len(posts)} labels ({len(pos)} narrative, {len(posts) - len(pos)} benign) for annotator '{annotator}'")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--n", type=int, default=150)
    e.add_argument("--mode", default="mixed", choices=["mixed", "priority", "random"])
    e.add_argument("--out", default="batch.json")
    e.add_argument("--annotator", default="claude")
    e.add_argument("--width", type=int, default=125)
    i = sub.add_parser("import")
    i.add_argument("batch")
    i.add_argument("labels")
    i.add_argument("--annotator", required=True)
    a = ap.parse_args()
    if a.cmd == "export":
        export(a.n, a.mode, Path(a.out), a.annotator, a.width)
    else:
        import_(Path(a.batch), Path(a.labels), a.annotator)


if __name__ == "__main__":
    main()
