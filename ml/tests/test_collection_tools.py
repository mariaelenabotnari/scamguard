"""Tests for the collection/labelling tools using a temporary collection folder."""

import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build_collected_dataset as B  # noqa: E402
import labels_io as L  # noqa: E402


@pytest.fixture()
def coll(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    monkeypatch.setattr(L, "RAW", raw)
    monkeypatch.setattr(L, "LABELS", tmp_path / "labels.jsonl")
    rows = [
        {"uid": f"ch:{i}", "channel": "ch", "group": "unknown", "message_id": i, "date": "2026-01-01",
         "text": ("Aceasta este propaganda si manipulare ordinara numarul %d" % i) if i % 3 == 0 else ("Vremea de maine in Chisinau este buna, numarul %d" % i)}
        for i in range(30)
    ]
    (raw / "ch.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return tmp_path


def test_load_posts_dedupes_near_identical_text(coll):
    (L.RAW / "other.jsonl").write_text(json.dumps({"uid": "o:1", "channel": "o", "message_id": 1, "text": "Vremea de maine in Chisinau este buna, numarul 1 https://x.y"}), encoding="utf-8")
    assert "o:1" not in L.load_posts()


def test_priority_queue_prefers_hinted_posts(coll):
    posts = L.load_posts()
    picks = [L.pick_next(posts, "a", "priority", random.Random(i)) for i in range(10)]
    assert all(p["_hint"] > 0 for p in picks)


def test_label_undo_and_skip_labelled(coll):
    posts = L.load_posts()
    L.record_label("ch:0", 4, "a", "priority")
    assert ("ch:0", "a") in L.current_labels("a")
    L.record_label("ch:0", None, "a")
    assert ("ch:0", "a") not in L.current_labels("a")
    L.record_label("ch:1", 10, "a")
    assert all(L.pick_next(posts, "a", "random", random.Random(s))["uid"] != "ch:1" for s in range(20))


def test_cohen_kappa_extremes():
    assert B.cohen_kappa([1, 2, 1, 2], [1, 2, 1, 2]) == 1.0
    assert B.cohen_kappa([1, 1, 2, 2], [2, 2, 1, 1]) == -1.0


def test_consensus_flags_disagreement(coll):
    posts = L.load_posts()
    L.record_label("ch:0", 4, "a")
    L.record_label("ch:0", 10, "b")
    L.record_label("ch:1", 10, "a")
    L.record_label("ch:1", 10, "b")
    final, disputes = B.consensus(posts, L.current_labels(), 1, False)
    assert "ch:1" in final and final["ch:1"]["label"] == 10
    assert [d["uid"] for d in disputes] == ["ch:0"]


def test_label_server_end_to_end(coll):
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer

    import label_server as S

    posts = L.load_posts()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), S.make_handler("tester", "priority", posts))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{port}"
        page = urllib.request.urlopen(base + "/").read().decode()
        assert "Label this Telegram post" in page
        nxt = json.loads(urllib.request.urlopen(base + "/api/next").read())
        uid = nxt["post"]["uid"]
        req = urllib.request.Request(base + "/api/label", data=json.dumps({"uid": uid, "label": 4, "queue": "priority"}).encode(), method="POST")
        urllib.request.urlopen(req)
        assert L.current_labels("tester")[(uid, "tester")]["label"] == 4
        urllib.request.urlopen(urllib.request.Request(base + "/api/undo", data=b"{}", method="POST"))
        assert (uid, "tester") not in L.current_labels("tester")
        bad = urllib.request.Request(base + "/api/label", data=json.dumps({"uid": uid, "label": 99}).encode(), method="POST")
        with pytest.raises(Exception):
            urllib.request.urlopen(bad)
    finally:
        srv.shutdown()
