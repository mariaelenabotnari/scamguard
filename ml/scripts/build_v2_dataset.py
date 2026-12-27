"""Builds dataset v2: more rows, language-matched text, merged rare classes, label-quality tiers, group-safe splits.

Differences from v1 (see docs/ml-training-audit.md):
  * all usable EUvsDisinfo rows (v1 stopped at 4,500), same ids so cached translations still apply;
  * English text tagged ro/ru is replaced by its machine translation (ml/data/processed/v2/translations.jsonl);
    English rows without a translation are flagged needs_translation, kept in pool_all.jsonl (Colab translates them) and left out of train/val/test.jsonl (--keep-untranslated to include them, NOT for training);
  * classes with < MIN_TRAIN_ROWS training rows are merged into 13 ("other disinformation");
  * every row gets label_quality: human | rule_gold | editorial (source tag) | topic_proxy (benign mapped from a news topic);
  * deterministic group-hash split (no group in two splits), exact-duplicate texts removed across splits;
  * gold and Telegram eval sets are copied unchanged and their texts are removed from train.
Usage: python ml/scripts/build_v2_dataset.py [--keep-untranslated]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT / "scripts"))
import build_dataset as v1  # noqa: E402
from audit_language_confound import detect_language  # noqa: E402

V1_DIR = ROOT / "data" / "processed" / "v1"
V2_DIR = ROOT / "data" / "processed" / "v2"
MIN_TRAIN_ROWS = 50
MERGE_INTO = 13


def norm_key(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def split_of(group_id: str) -> str:
    h = int(hashlib.sha1(group_id.encode()).hexdigest(), 16) % 1000
    return "train" if h < 800 else "val" if h < 900 else "test"


def quality_of(r: dict) -> str:
    if r.get("label_method") == "human":
        return "human"
    if r.get("source_name") == "EUvsDisinfo":
        return "editorial"
    if r.get("is_disinformation"):
        return "dataset_disinfo"
    return "topic_proxy"


def load_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()] if p.exists() else []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep-untranslated", action="store_true")
    args = ap.parse_args()
    cfg = v1.load_label_map()
    pool = (
        v1.build_euvsdisinfo_records(cfg, max_items=100000)
        + v1.build_moroco_records(max_samples=1500)
        + v1.build_gazeta_records(max_samples=1200)
        + v1.build_fakerom_records(max_samples=500)
        + v1.build_audited_seed_records()
    )
    trans = {r["id"]: r for r in load_jsonl(V2_DIR / "translations.jsonl")}
    eval_keys = {norm_key(r["text"]) for n in ("gold", "telegram_labeled_400", "telegram_test") for r in load_jsonl(V1_DIR / f"{n}.jsonl")}

    stats = Counter()
    seen, rows = set(), []
    for r in pool:
        r = dict(r)
        r["detected_language"] = detect_language(r["text"])
        if r["detected_language"] == "en" and r.get("language") in ("ro", "ru"):
            t = trans.get(r["id"])
            if t:
                r["text_en"], r["text"], r["translated"] = r["text"], t["text_tr"], True
                r["detected_language"] = detect_language(r["text"])
            else:
                r["needs_translation"] = True
                stats["awaiting_translation"] += 1
        k = norm_key(r["text"])
        if len(k) < 20 or k in seen or k in eval_keys:
            stats["dropped_dup_or_eval_overlap"] += 1
            continue
        seen.add(k)
        r["label_quality"] = quality_of(r)
        r["label_verified"] = r["label_quality"] == "human"
        r["split"] = split_of(r["group_id"])
        rows.append(r)

    train_counts = Counter(r["primary_label"] for r in rows if r["split"] == "train")
    merged = sorted(c for c, n in train_counts.items() if n < MIN_TRAIN_ROWS and c != MERGE_INTO)
    for r in rows:
        r["original_label"] = r["primary_label"]
        if r["primary_label"] in merged:
            r["primary_label"], r["labels"] = MERGE_INTO, [MERGE_INTO]
    v1.save_split_jsonl(rows, V2_DIR / "pool_all.jsonl")  # includes rows still awaiting translation (Colab fills them)
    for split in ("train", "val", "test"):
        out = [r for r in rows if r["split"] == split and (args.keep_untranslated or not r.get("needs_translation"))]
        v1.save_split_jsonl(out, V2_DIR / f"{split}.jsonl")
    for name in ("gold", "telegram_labeled_400", "telegram_test", "telegram_train"):
        src = load_jsonl(V1_DIR / f"{name}.jsonl")
        for r in src:
            r["original_label"] = r["primary_label"]
            if r["primary_label"] in merged:
                r["primary_label"] = MERGE_INTO
        v1.save_split_jsonl(src, V2_DIR / f"{name}.jsonl")
    summary = {
        "rows": len(rows), "merged_into_13": merged, "dropped": dict(stats),
        "translated_rows": sum(1 for r in rows if r.get("translated")),
        "per_split": {s: dict(sorted(Counter(r["primary_label"] for r in rows if r["split"] == s).items())) for s in ("train", "val", "test")},
        "label_quality": dict(Counter(r["label_quality"] for r in rows)),
    }
    (V2_DIR / "build_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
