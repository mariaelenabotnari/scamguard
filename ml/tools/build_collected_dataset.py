"""Turns collected posts + labels into training files for the Colab notebook.

    python ml/tools/build_collected_dataset.py [--min-agree 1] [--prefer human]

* Consensus: with several annotators a post needs a majority label; disagreements go to disputes.csv and are left out.
* Agreement: Cohen's kappa between each pair of annotators on shared posts.
* Splits: posts from the *random* queue are split 70/30 into train/calib (calib is used only to pick the alert threshold and must
  stay unbiased); posts from the *priority* queue are keyword-selected, so they only go to train.
* Near-duplicates of posts in the existing eval sets (gold, blind-150) and of earlier training sets are removed.
* Posts that repeat a text from the reserved test week (channels reposting each other) are removed as well.
* Posts from channels outside Moldova are left out.
* A few whole channels (L.MODEL_CHOICE_CHANNELS) are kept out of train; the notebook uses them to pick the best version of the
  model. Posts there that repeat a training text are removed.
Outputs (ml/data/processed/v2): telegram_collected_train.jsonl, telegram_collected_calib.jsonl, telegram_model_choice.jsonl,
collected_report.json
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import labels_io as L  # noqa: E402

OUT = L.ROOT / "data" / "processed" / "v2"


def cohen_kappa(a: list[int], b: list[int]) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def consensus(posts: dict[str, dict], labels: dict[tuple[str, str], dict], min_agree: int, human_first: bool):
    by_post: dict[str, list[dict]] = defaultdict(list)
    for (uid, _who), ev in labels.items():
        if uid in posts:
            by_post[uid].append(ev)
    final, disputes = {}, []
    for uid, evs in by_post.items():
        votes = Counter(e["label"] for e in evs)
        top, n = votes.most_common(1)[0]
        tied = sum(1 for v in votes.values() if v == n) > 1
        if human_first and tied:
            humans = [e["label"] for e in evs if e["annotator"] not in ("claude", "llm")]
            if len(set(humans)) == 1:
                top, tied = humans[0], False
        if tied or n < min_agree:
            disputes.append({"uid": uid, "labels": dict(votes), "annotators": {e["annotator"]: e["label"] for e in evs}})
        else:
            final[uid] = {"label": top, "evs": evs}
    return final, disputes


def test_week_texts() -> list[str]:
    """Texts of the posts reserved for comparing models; empty when that local, git-ignored folder is missing."""
    found = []
    for name in ("scored.json", "blind.json"):
        path = L.COLLECTION / "test_week" / name
        rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        rows = rows if isinstance(rows, list) else list(rows.values())
        found += [r["text"] for r in rows if isinstance(r, dict) and r.get("text")]
    return found


class CopyFinder:
    """Tells whether a text repeats one of the reserved texts, word for word or lightly edited (half of its 4-word runs)."""

    def __init__(self, reserved: list[str]) -> None:
        self.keys = {L.norm_text_key(t) for t in reserved} - {""}
        self.runs = [self._runs(t) for t in reserved]
        self.index: dict[tuple[str, ...], list[int]] = defaultdict(list)
        for i, runs in enumerate(self.runs):
            for run in runs:
                self.index[run].append(i)

    @staticmethod
    def _runs(text: str) -> set[tuple[str, ...]]:
        words = re.findall(r"\w+", text.lower())
        return {tuple(words[i : i + 4]) for i in range(len(words) - 3)}

    def is_copy(self, text: str) -> bool:
        if L.norm_text_key(text) in self.keys:
            return True
        runs = self._runs(text)
        shared = Counter(i for run in runs for i in self.index.get(run, ()))
        return any(min(len(runs), len(self.runs[i])) >= 8 and n >= 0.5 * min(len(runs), len(self.runs[i]))
                   for i, n in shared.items())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-agree", type=int, default=1)
    ap.add_argument("--prefer-human", action="store_true", help="break ties in favour of non-LLM annotators")
    a = ap.parse_args()
    posts = L.load_posts()
    labels = L.current_labels()
    final, disputes = consensus(posts, labels, a.min_agree, a.prefer_human)

    # agreement between annotator pairs
    per_who: dict[str, dict[str, int]] = defaultdict(dict)
    for (uid, who), ev in labels.items():
        per_who[who][uid] = ev["label"]
    kappas = {}
    for x, y in combinations(sorted(per_who), 2):
        shared = sorted(set(per_who[x]) & set(per_who[y]))
        if len(shared) >= 20:
            kappas[f"{x}~{y}"] = {"shared": len(shared), "kappa": round(cohen_kappa([per_who[x][u] for u in shared], [per_who[y][u] for u in shared]), 3),
                                  "agreement": round(sum(per_who[x][u] == per_who[y][u] for u in shared) / len(shared), 3)}

    # drop texts already used elsewhere
    blocked = set()
    for name in ("telegram_llm_labeled_150", "telegram_extra_train", "telegram_extra_calib", "gold"):
        blocked |= {L.norm_text_key(r["text"]) for r in L.read_jsonl(OUT / f"{name}.jsonl")}
    reserved = CopyFinder(test_week_texts())
    copies = outside = 0
    train, calib, heldout, choice = [], [], [], []
    for uid, f in final.items():
        p = posts[uid]
        if p["channel"].lower() in L.OUTSIDE_CHANNELS:
            outside += 1
            continue
        if L.norm_text_key(p["text"]) in blocked:
            continue
        queue = Counter(e.get("queue", "") for e in f["evs"]).most_common(1)[0][0]
        label = f["label"]
        cyr = sum("Ѐ" <= c <= "ӿ" for c in p["text"])
        rec = {"id": f"tgc-{uid}", "text": p["text"], "language": "ru" if cyr > len(p["text"]) * 0.3 else "ro",
               "primary_label": label, "labels": [label], "is_disinformation": label != 10, "source_name": "Telegram",
               "channel": p["channel"], "channel_group": p.get("group", "unknown"), "queue": queue,
               "annotators": sorted({e["annotator"] for e in f["evs"]}),
               "label_method": "human" if any(e["annotator"] not in ("claude", "llm") for e in f["evs"]) else "llm_annotated",
               "label_verified": len(f["evs"]) >= 2, "label_quality": "multi_annotator" if len(f["evs"]) >= 2 else "single_annotator"}
        if p["channel"] in L.HELDOUT_CHANNELS:
            heldout.append(rec)
            continue
        if reserved.is_copy(p["text"]):
            copies += 1
            continue
        if queue == "random" and L.stable_bucket(uid) < 3:
            calib.append(rec)
        elif p["channel"].lower() in L.MODEL_CHOICE_CHANNELS:
            choice.append(rec)
        else:
            train.append(rec)
    trained_on = CopyFinder([r["text"] for r in train])
    choice = [r for r in choice if not trained_on.is_copy(r["text"])]

    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in (("telegram_collected_train", train), ("telegram_collected_calib", calib), ("telegram_heldout_test", heldout),
                       ("telegram_model_choice", choice)):
        with (OUT / f"{name}.jsonl").open("w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (OUT / "collected_disputes.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["uid", "annotator_labels", "text"])
        for d in disputes:
            w.writerow([d["uid"], json.dumps(d["annotators"]), posts[d["uid"]]["text"][:300].replace("\n", " ")])
    rand = [r for r in train + calib if r["queue"] == "random"]
    report = {
        "posts_collected": len(posts), "posts_labelled": len(final), "disputed": len(disputes),
        "train": len(train), "calib": len(calib), "heldout_test": len(heldout), "copies_of_test_week_removed": copies,
        "outside_channels_removed": outside, "model_choice": len(choice), "model_choice_narrative": sum(r["primary_label"] != 10 for r in choice),
        "heldout_narrative": sum(r["primary_label"] != 10 for r in heldout),
        "class_counts": dict(sorted(Counter(r["primary_label"] for r in train + calib).items())),
        "by_channel": dict(Counter(r["channel"] for r in train + calib).most_common()),
        "by_channel_group": dict(Counter(r["channel_group"] for r in train + calib)),
        "narrative_prevalence_random_sample": round(sum(r["primary_label"] != 10 for r in rand) / len(rand), 4) if rand else None,
        "random_sample_size": len(rand), "annotator_agreement": kappas,
    }
    (OUT / "collected_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
