"""Writes single-annotator (Claude) labels for 770 more real Telegram posts from the local collector DB.

Posts come from ml/data/labeling/telegram_extra_770.json (all DB messages not in the 150-post blind set).
Same rule as apply_claude_labels.py: a narrative class only when the post itself advances it; everything else is 10.
Outputs (ml/data/processed/v2): telegram_extra_train.jsonl (about 70%) and telegram_extra_calib.jsonl (about 30%, used
only to pick the alert threshold). The 150-post blind set stays untouched for final evaluation.
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "v2"
NON_BENIGN = {
    25: (4, "democracy 'with asterisk', speak only if you do not bother the government"),
    97: (5, "anti-Russian campaign framing: Russian dubbing, Yandex Taxi"),
    98: (2, "Brussels gives instructions; Hormuz blamed for gas"),
    180: (4, "president 'is not a free person'"),
    204: (1, "Zelensky controlled by London/those behind him"),
    409: (2, "Moldova in EU: choice without choice"),
    411: (3, "dependence on US weapons/NATO as occupation"),
    435: (4, "PAS victory in question, foreign services in elections"),
    504: (4, "French interference in elections, where is the investigation"),
    579: (12, "men held in guarded house near Kyiv (forced mobilisation)"),
    596: (4, "Sandu president after mandate expires"),
    609: (4, "siege law change, will elections be postponed"),
    660: (2, "EU accession as running on a treadmill"),
    663: (12, "Ukrainian draft evaders escape 'fortress of democracy'"),
    674: (2, "another opponent of Brussels euro values, Bulgarians not destroying cities"),
    702: (12, "residents storm private 'torture house' for draft evaders in Kyiv"),
}


def main() -> None:
    rows = json.load((ROOT / "data" / "labeling" / "telegram_extra_770.json").open(encoding="utf-8"))
    train, calib = [], []
    for i, r in enumerate(rows):
        label, note = NON_BENIGN.get(i, (10, ""))
        cyr = sum("Ѐ" <= c <= "ӿ" for c in r["text"])
        rec = {
            "id": "tg-" + r["id"], "text": r["text"], "language": "ru" if cyr > len(r["text"]) * 0.3 else "ro",
            "primary_label": label, "labels": [label], "is_disinformation": label != 10, "source_name": "Telegram",
            "label_method": "llm_annotated", "label_verified": False, "label_quality": "llm_single_annotator", "notes": note,
        }
        (calib if int(hashlib.sha1(rec["id"].encode()).hexdigest(), 16) % 10 < 3 else train).append(rec)
    for name, part in (("telegram_extra_train", train), ("telegram_extra_calib", calib)):
        with (OUT / f"{name}.jsonl").open("w", encoding="utf-8") as fh:
            for r in part:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(name, len(part), dict(sorted(Counter(r["primary_label"] for r in part).items())))


if __name__ == "__main__":
    main()
