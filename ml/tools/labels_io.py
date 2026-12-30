"""Shared helpers for the data-collection and labelling tools (stdlib only)."""

from __future__ import annotations

import hashlib
import json
import random
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLLECTION = ROOT / "data" / "collection"
RAW = COLLECTION / "raw"
LABELS = COLLECTION / "labels.jsonl"

# Reserved for the test set, so the test covers channels the model has never seen.
HELDOUT_CHANNELS = {"smuglianka", "briefmd", "megavata", "moldavskiyefir", "pandorapmr", "moldova_cenzura"}

# Their week of 20-27 December 2026 was used to test the model on unseen channels, so they stay out of training too.
TEST_WEEK_CHANNELS = {"canal5ru", "kpmoldova", "tv8md", "enewsmd", "vedomostimd", "salutmd"}

# Used only to pick the best version of the model during training. Moldovan news and propaganda channels, never trained on.
MODEL_CHOICE_CHANNELS = {"kotletipmr", "dimoglonina", "moldavskii_piston", "tokanamd",
                         "jurnal_tv", "newsmdv", "balti_newsmd", "latebuimistru"}

# Channels from other countries. Their posts were labelled earlier, but the model is trained on Moldovan channels only.
OUTSIDE_CHANNELS = {"tsargradtv", "delyagin", "khazinml", "legitimniy", "rvssu", "katasonovvu", "activenewsro",
                    "r3mediaro", "sensible_person", "videocenzurate"}

CATEGORIES = {
    10: "Benign / not disinformation", 1: "War in Ukraine / Russia justification", 2: "Anti-EU / Europe falling apart",
    3: "Anti-NATO / anti-West", 4: "Moldova government & elections delegitimisation", 5: "Russophobia, language, identity",
    6: "Sanctions, energy prices, economy fear", 7: "Transnistria / Gagauzia separatism", 8: "Health, vaccines, conspiracy",
    9: "Traditional values / religion / anti-LGBT", 11: "Financial panic, bank runs, currency", 12: "Forced mobilisation / border militarisation",
    13: "Other disinformation",
}

# Cheap keyword hints used ONLY to surface posts worth a human look. They over-flag and are never used as labels.
_HINTS = re.compile(
    r"(propagand|fals|dezinform|дезинформ|фейк|manipul|trădar|tradar|предател|corupt|коррупц|fraud|фальсиф|"
    r"mobiliz|мобилиз|повестк|ТЦК|tck|vaccin|вакцин|biolab|биолаборатор|lgbt|лгбт|nato|нато|bruxelles|брюссел|"
    r"rusofob|русофоб|transnistr|приднестров|gagauz|гагауз|denazific|нацист|nazi|sancțiun|санкц|"
    r"bank|банк|depozit|вклад|devalor|девальв|război|война|marionet|кукол|colonie|колони)",
    re.I,
)


def norm_text_key(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"https?://\S+|@\w+", " ", text)).strip().lower()


def hint_score(text: str) -> int:
    return len(_HINTS.findall(text))


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_posts() -> dict[str, dict]:
    """All collected posts keyed by uid, one near-duplicate text kept (bilingual reposts, copy-paste across channels)."""
    labelled = {e["uid"] for e in read_jsonl(LABELS)}
    rows = [p for f in sorted(RAW.glob("*.jsonl")) for p in read_jsonl(f)]
    rows.sort(key=lambda p: p["uid"] not in labelled)  # stable: a labelled copy wins over a repost, so new channels never drop labels
    posts: dict[str, dict] = {}
    seen_text: set[str] = set()
    for p in rows:
        k = norm_text_key(p["text"])
        if len(k) < 25 or k in seen_text:
            continue
        seen_text.add(k)
        p["_hint"] = hint_score(p["text"])  # computed once; pick_next runs often
        posts[p["uid"]] = p
    return posts


def load_labels() -> list[dict]:
    """Label events in order; an undo is recorded as label=None."""
    return read_jsonl(LABELS)


def current_labels(annotator: str | None = None) -> dict[tuple[str, str], dict]:
    """Latest label per (uid, annotator); undone labels removed."""
    cur: dict[tuple[str, str], dict] = {}
    for ev in load_labels():
        key = (ev["uid"], ev["annotator"])
        if ev.get("label") is None:
            cur.pop(key, None)
        else:
            cur[key] = ev
    return {k: v for k, v in cur.items() if annotator is None or k[1] == annotator}


def pick_next(posts: dict[str, dict], annotator: str, mode: str = "mixed", rng: random.Random | None = None) -> dict | None:
    """Next unlabelled post for this annotator.

    mode: 'random' (uniform, gives an unbiased prevalence/threshold sample), 'priority' (highest keyword-hint score first),
    'mixed' (about 35% random, 65% priority). The queue used is returned in the post as `_queue`.
    """
    rng = rng or random
    done = {uid for (uid, who) in current_labels(annotator)}
    todo = [p for uid, p in posts.items() if uid not in done]
    if not todo:
        return None
    queue = mode if mode != "mixed" else ("random" if rng.random() < 0.35 else "priority")
    if queue == "priority":
        hinted = [p for p in todo if p.get("_hint", 0) > 0]
        pool = sorted(hinted, key=lambda p: -p["_hint"])[:200] if hinted else todo
        choice = rng.choice(pool[:50]) if len(pool) > 50 else rng.choice(pool)
    else:
        choice = rng.choice(todo)
    return {**choice, "_queue": queue, "_hint": choice.get("_hint", hint_score(choice["text"]))}


def record_label(uid: str, label: int | None, annotator: str, queue: str = "", note: str = "") -> dict:
    ev = {"uid": uid, "label": label, "annotator": annotator, "queue": queue, "note": note, "ts": int(time.time())}
    append_jsonl(LABELS, ev)
    return ev


def stable_bucket(key: str, mod: int = 10) -> int:
    return int(hashlib.sha1(key.encode()).hexdigest(), 16) % mod
