"""Audits whether class labels can be predicted from the *language/source* of a row instead of its content.

Why: in v1 almost every disinformation row is English text tagged `ro`/`ru`, while almost every benign row
is genuine Romanian/Russian news. A classifier can then score well by detecting "is English?".

Usage: python ml/scripts/audit_language_confound.py [--data ml/data/processed/v1] [--out ml/reports/language_confound_audit.json]
Pure standard library, so it also runs in Colab before any install.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

_CYR = re.compile(r"[Ѐ-ӿ]")
_RO = re.compile(r"[ăâîșțşţĂÂÎȘȚŞŢ]")
_EN_WORDS = frozenset(
    "the of and to in is that for with was are as by on from this has have not be it at an or its their".split()
)
_RO_WORDS = frozenset("și de la în cu pe este care din că pentru sunt au fost mai sau dar ce nu se un o".split())


def detect_language(text: str) -> str:
    """Cheap script + stopword language guess: 'ru', 'ro', 'en' or 'other'. No dependencies."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "other"
    if sum(1 for c in letters if _CYR.match(c)) / len(letters) > 0.5:
        return "ru"
    words = re.findall(r"[a-zăâîșțşţ]+", text.lower())
    if not words:
        return "other"
    en = sum(w in _EN_WORDS for w in words) / len(words)
    ro = sum(w in _RO_WORDS for w in words) / len(words) + (0.05 if _RO.search(text) else 0.0)
    if en >= 0.12 and en > ro:
        return "en"
    if ro >= 0.08:
        return "ro"
    return "en" if en > ro else "other"


def load(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def audit_split(rows: list[dict]) -> dict:
    by_class: dict[int, Counter] = defaultdict(Counter)
    tag_vs_real: Counter = Counter()
    for r in rows:
        real = detect_language(r["text"])
        by_class[int(r["primary_label"])][real] += 1
        tag_vs_real[(r.get("language", "?"), real)] += 1
    disinfo = [r for r in rows if r.get("is_disinformation")]
    benign = [r for r in rows if not r.get("is_disinformation")]

    def share(rs: list[dict], lang: str) -> float:
        return round(sum(detect_language(r["text"]) == lang for r in rs) / max(len(rs), 1), 4)

    en_baseline_acc = (
        round(
            (sum(detect_language(r["text"]) == "en" for r in disinfo)
             + sum(detect_language(r["text"]) != "en" for r in benign)) / max(len(rows), 1),
            4,
        )
        if rows
        else 0.0
    )
    return {
        "rows": len(rows),
        "english_share_of_disinformation": share(disinfo, "en"),
        "english_share_of_benign": share(benign, "en"),
        "mislabelled_language_tag_rows": sum(n for (tag, real), n in tag_vs_real.items() if tag != real),
        # Accuracy of the trivial rule "English => disinformation, otherwise benign" on the binary task.
        "is_english_rule_binary_accuracy": en_baseline_acc,
        "real_language_by_class": {str(k): dict(v) for k, v in sorted(by_class.items())},
        "duplicate_texts": len(rows) - len({r["text"].strip().lower() for r in rows}),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="ml/data/processed/v1")
    ap.add_argument("--out", default="ml/reports/language_confound_audit.json")
    args = ap.parse_args()
    report: dict[str, dict] = {}
    for name in ("train", "val", "test", "gold", "telegram_labeled_400"):
        p = Path(args.data) / f"{name}.jsonl"
        if p.exists():
            report[name] = audit_split(load(p))
            r = report[name]
            print(
                f"{name:22s} rows={r['rows']:5d}  EN-share disinfo={r['english_share_of_disinformation']:.2f} "
                f"benign={r['english_share_of_benign']:.2f}  'is-English' rule acc={r['is_english_rule_binary_accuracy']:.2f}"
            )
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
