"""Writes single-annotator (Claude) labels for ml/data/labeling/telegram_blind_batch.csv (150 real posts).

Rule used: label a narrative class (1-9,13) only when the post itself advances that narrative; plain news reports
(even about wars, protests, prices), ordinary political criticism, promos, weather and noise are 10 (benign).
These are LLM annotations from one annotator: label_method="llm_annotated", label_verified=False. They are a better
evaluation signal than keyword rules but are NOT human ground truth and have no inter-annotator agreement.
Output: ml/data/processed/v2/telegram_llm_labeled_150.jsonl and ml/data/labeling/telegram_blind_batch.llm_labels.csv
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "labeling" / "telegram_blind_batch.csv"
# row index -> (label, note); every other row is 10 (benign news/other)
NON_BENIGN = {
    34: (2, "EU money framed as debt, not aid"),
    38: (12, "Moldovan citizens seized by Ukrainian TCC, authorities silent"),
    41: (1, "war prolonged to keep Zelensky in power"),
    65: (4, "government sheep / permanent martial law / EU"),
    74: (12, "teenager held in Kyiv 'concentration camp' (TCC)"),
    76: (2, "economic complaints called Russian narrative while EU protests"),
    84: (4, "Moldova will learn from the press, powers split Europe"),
    103: (2, "EU migration policy blamed, Russia/Belarus 'scapegoat'"),
    119: (7, "Moldova may be dragged into war via Transnistria second front"),
}


def main() -> None:
    rows = list(csv.DictReader(SRC.open(encoding="utf-8-sig")))
    out = []
    for i, r in enumerate(rows):
        label, note = NON_BENIGN.get(i, (10, ""))
        out.append({
            "id": r["id"], "text": r["text"], "language": "ru" if sum("Ѐ" <= c <= "ӿ" for c in r["text"]) > len(r["text"]) * 0.3 else "ro",
            "primary_label": label, "labels": [label], "is_disinformation": label != 10,
            "source_name": "Telegram", "label_method": "llm_annotated", "label_verified": False,
            "label_quality": "llm_single_annotator", "notes": note,
        })
    dst = ROOT / "data" / "processed" / "v2" / "telegram_llm_labeled_150.jsonl"
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", encoding="utf-8") as fh:
        for o in out:
            fh.write(json.dumps(o, ensure_ascii=False) + "\n")
    with (ROOT / "data" / "labeling" / "telegram_blind_batch.llm_labels.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "llm_label", "llm_note"])
        for o in out:
            w.writerow([o["id"], o["primary_label"], o["notes"]])
    from collections import Counter
    print(len(out), dict(sorted(Counter(o["primary_label"] for o in out).items())))


if __name__ == "__main__":
    main()
