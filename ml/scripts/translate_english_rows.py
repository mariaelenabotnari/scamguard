"""Machine-translates English rows tagged ro/ru into their tagged language (MarianMT), resumable.

Output: ml/data/processed/v2/translations.jsonl with {id, language, text_tr}. Re-running skips finished ids.
Usage: python ml/scripts/translate_english_rows.py [--limit N] [--batch 16] [--max-chars 700]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from audit_language_confound import detect_language  # noqa: E402

V1 = ROOT / "data" / "processed" / "v1"
OUT = ROOT / "data" / "processed" / "v2" / "translations.jsonl"
MODELS = {"ro": "Helsinki-NLP/opus-mt-en-ro", "ru": "Helsinki-NLP/opus-mt-en-ru"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--max-chars", type=int, default=700)
    args = ap.parse_args()
    import torch
    from transformers import MarianMTModel, MarianTokenizer

    torch.set_num_threads(max(1, (torch.get_num_threads())))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if OUT.exists():
        done = {json.loads(l)["id"] for l in OUT.open(encoding="utf-8") if l.strip()}
    todo: dict[str, list[dict]] = {"ro": [], "ru": []}
    pool = OUT.parent / "pool_all.jsonl"  # built by build_v2_dataset.py; falls back to the v1 splits
    files = [pool] if pool.exists() else [V1 / f"{s}.jsonl" for s in ("train", "val", "test")]
    for f in files:
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            if r["id"] in done or r.get("language") not in todo:
                continue
            if r.get("needs_translation") or (not pool.exists() and detect_language(r["text"]) == "en"):
                todo[r["language"]].append(r)
    if args.limit:
        todo = {k: v[: args.limit] for k, v in todo.items()}
    t0, n = time.time(), 0
    with OUT.open("a", encoding="utf-8") as fh:
        for lang, rows in todo.items():
            if not rows:
                continue
            tok = MarianTokenizer.from_pretrained(MODELS[lang])
            model = MarianMTModel.from_pretrained(MODELS[lang]).eval()
            rows.sort(key=lambda r: len(r["text"]))
            for i in range(0, len(rows), args.batch):
                chunk = rows[i : i + args.batch]
                enc = tok([r["text"][: args.max_chars] for r in chunk], return_tensors="pt",
                          padding=True, truncation=True, max_length=200)
                with torch.no_grad():
                    gen = model.generate(**enc, num_beams=1, max_new_tokens=200)
                for r, t in zip(chunk, tok.batch_decode(gen, skip_special_tokens=True)):
                    fh.write(json.dumps({"id": r["id"], "language": lang, "text_tr": t}, ensure_ascii=False) + "\n")
                fh.flush()
                n += len(chunk)
                if (i // args.batch) % 10 == 0:
                    print(f"{lang}: {n} done, {n / (time.time() - t0):.2f} rows/s", flush=True)
    print("finished", n, "rows")


if __name__ == "__main__":
    main()
