"""Adding a channel goes through Telegram (real title/subscribers + 30-day backfill)."""

from fastapi.testclient import TestClient

from app.core.dependencies import get_auth_service, get_collector_service
from app.dtos.watchlist_dto import WatchlistChannelDto
from app.main import create_app
from app.services.telegram_client import UnconfiguredTelegramClientAdapter
from tests.test_auth import _build_services


class _RecordingCollector:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, int]] = []

    def resolve_and_add_channel(
        self, handle_or_url: str, added_by: str, backfill_days: int = 7
    ) -> WatchlistChannelDto:
        self.calls.append((handle_or_url, added_by, backfill_days))
        return WatchlistChannelDto(
            id="ch-real_news",
            handle="@real_news",
            title="Real News",
            language="RO",
            status="active",
            addedBy=added_by,
            addedAt="2026-12-26",
            subscribersCount=48213,
        )


def _login(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "ion.rusu@scamguard.md", "password": "journalist2026"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['accessToken']}"}


def test_add_channel_resolves_on_telegram_and_backfills_30_days() -> None:
    app = create_app()
    auth_service = _build_services()
    collector = _RecordingCollector()
    app.dependency_overrides[get_auth_service] = lambda: auth_service
    app.dependency_overrides[get_collector_service] = lambda: collector
    client = TestClient(app)

    res = client.post(
        "/api/v1/watchlist",
        json={"handleOrUrl": "@real_news"},
        headers=_login(client),
    )

    assert res.status_code == 201
    assert res.json()["subscribersCount"] == 48213
    assert collector.calls == [("@real_news", "ion.rusu@scamguard.md", 30)]


def test_add_channel_says_telegram_is_not_connected_instead_of_faking_data() -> None:
    import pytest

    from app.core.errors import AppError

    with pytest.raises(AppError) as exc:
        UnconfiguredTelegramClientAdapter().resolve_channel("@anything_here")
    assert exc.value.status_code == 503
    assert exc.value.code == "TELEGRAM_NOT_CONNECTED"
