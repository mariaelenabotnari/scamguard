"""The frontend tests use recorded responses; this keeps them equal in shape to the real ones.

After changing a response on purpose, record them again:

    RECORD_API_RESPONSES=1 python -m pytest tests/test_frontend_contract.py
"""

import json
import os
from pathlib import Path

from app.services.channel_directory import DirectoryChannel
from tests.support import ApiHarness, post

RECORDED = Path(__file__).resolve().parents[2] / "frontend/src/test/api-responses.json"

NATO = "Moldova va fi obligată să intre în NATO chiar luna viitoare, spun surse din guvern"
NEWS = "Primăria capitalei anunță că două străzi din centru vor fi închise sâmbătă pentru reparații"


def _shape(value: object) -> object:
    """Field names and value types; numbers count as one type and lists as their first item."""
    if isinstance(value, dict):
        return {key: _shape(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_shape(value[0])] if value else []
    if isinstance(value, bool) or value is None:
        return type(value).__name__
    return "number" if isinstance(value, int | float) else type(value).__name__


def _responses() -> dict[str, object]:
    api = ApiHarness()
    user = api.register("ana_test")
    other = api.register("ion_test")
    api.publish(
        post("first_news", 1, NATO, 100),
        post("second_news", 7, f"URGENT! {NATO}. Distribuie!", 95),
        post("third_news", 4, NATO, 40),
        post("third_news", 5, NEWS, 20),
        post("first_news", 2, NEWS, 90),
        post("second_news", 8, NEWS, 30),
        post("first_news", 3, "NATO pregătește copiii pentru război, scrie un singur canal", 10),
    )
    api.directory_entries.append(DirectoryChannel("@third_news", "News", "Note", "https://x.md"))
    api.add(other, "third_news")
    api.add(user, "first_news", "second_news")

    def get(path: str) -> object:
        response = api.client.get(f"/api/v1{path}", headers=user)
        assert response.status_code == 200, response.text
        return response.json()

    groups = get("/groups")
    assert isinstance(groups, list)
    flagged = next(g["id"] for g in groups if g["label"]["status"] == "possible_narrative")
    return {
        "/watchlist": get("/watchlist"),
        "/watchlist/ch-first-news": get("/watchlist/ch-first-news"),
        "/groups": groups,
        "/groups/:id": get(f"/groups/{flagged}"),
        "/narratives": get("/narratives"),
        "/alerts": get("/alerts"),
        "/search": get("/search?q=news"),
        "/analysis/status": get("/analysis/status"),
        "/suggestions": get("/suggestions"),
        "/single-posts": get("/single-posts"),
        "/meta/shell-summary": get("/meta/shell-summary"),
        "/export/quota": get("/export/quota"),
    }


def test_recorded_responses_match_the_real_api() -> None:
    real = _responses()
    if os.getenv("RECORD_API_RESPONSES"):
        RECORDED.write_text(
            json.dumps(real, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
    assert _shape(json.loads(RECORDED.read_text(encoding="utf-8"))) == _shape(real)
