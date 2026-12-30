"""Choosing a period: the last days, or whole days between two dates."""

from datetime import UTC, date, datetime, timedelta

from app.services.period import Period
from app.services.time_format import CHISINAU
from tests.support import ApiHarness, post

DAY = 24 * 60
TEXT = "Primăria capitalei anunță că două străzi din centru vor fi închise sâmbătă pentru reparații"


def _epoch(iso: str) -> int:
    return int(datetime.fromisoformat(iso).replace(tzinfo=UTC).timestamp())


def test_dates_are_whole_days_in_chisinau_time() -> None:
    winter = Period.between(date(2026, 12, 1), date(2026, 12, 2))
    assert (winter.since, winter.until) == (_epoch("2026-11-30T22:00"), _epoch("2026-12-02T22:00"))
    # The clocks change on this day, which has 25 hours.
    autumn = Period.between(date(2026, 10, 25), date(2026, 10, 25))
    assert autumn.until - autumn.since == 25 * 3600


def test_a_missing_date_leaves_that_side_open() -> None:
    assert Period.between(None, date(2026, 12, 1)).since == 0
    assert Period.between(date(2026, 12, 1), None).until > _epoch("2100-01-01T00:00")


def _shared_ten_days_ago() -> tuple[ApiHarness, dict[str, str]]:
    api = ApiHarness()
    user = api.register("ana_test")
    api.publish(
        post("first_news", 1, TEXT, 10 * DAY + 5),
        post("second_news", 1, TEXT, 10 * DAY),
    )
    api.add(user, "first_news", "second_news")
    return api, user


def test_groups_and_suggestions_between_two_dates() -> None:
    api, user = _shared_ten_days_ago()
    today = datetime.now(CHISINAU).date()

    def ago(days: int) -> str:
        return (today - timedelta(days=days)).isoformat()

    def count(params: str) -> int:
        response = api.client.get(f"/api/v1/groups?{params}", headers=user)
        assert response.status_code == 200, response.text
        return len(response.json())

    assert count("") == 1
    assert count(f"from={ago(12)}&to={ago(8)}") == 1
    assert count(f"from={ago(8)}&to={ago(0)}") == 0
    assert count(f"to={ago(12)}") == 0
    assert count(f"from={ago(12)}") == 1
    assert count(f"days=3&from={ago(12)}&to={ago(8)}") == 1  # dates win
    response = api.client.get(f"/api/v1/suggestions?from={ago(12)}&to={ago(8)}", headers=user)
    assert response.status_code == 200


def test_impossible_dates_are_refused() -> None:
    api, user = _shared_ten_days_ago()
    response = api.client.get("/api/v1/groups?from=2026-12-02&to=2026-12-01", headers=user)
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "The first date must not be after the last date."
    for params in ("from=yesterday", "to=9999-12-31", "from=2026-02-30"):
        assert api.client.get(f"/api/v1/groups?{params}", headers=user).status_code == 422
