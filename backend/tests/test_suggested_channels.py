from app.services.channel_directory import CHANNELS, DirectoryChannel
from tests.support import ApiHarness, post

NATO = "Moldova va fi obligată să intre în NATO chiar luna viitoare, spun surse din guvern"
NEWS = "Primăria capitalei anunță că două străzi din centru vor fi închise sâmbătă pentru reparații"
ELSEWHERE = "Echipa națională de volei a câștigat turneul regional după un meci de cinci seturi"


def _app_with_a_listed_channel() -> tuple[ApiHarness, dict[str, str]]:
    api = ApiHarness()
    api.directory_entries.append(DirectoryChannel("@listed_news", "News", "Note", "https://x.md"))
    api.directory_entries.append(DirectoryChannel("@other_listed", "News"))
    api.publish(
        post("my_news", 1, NATO, 100),
        post("my_news", 2, NEWS, 90),
        post("listed_news", 1, NATO, 95),
        post("listed_news", 2, NEWS, 60),
        # Only listed channels post this: nobody's business.
        post("listed_news", 3, ELSEWHERE, 50),
        post("other_listed", 1, ELSEWHERE, 40),
    )
    user = api.register("ana_test")
    api.add(user, "my_news")
    return api, user


def _get(api: ApiHarness, user: dict[str, str], path: str) -> object:
    response = api.client.get(f"/api/v1{path}", headers=user)
    assert response.status_code == 200, response.text
    return response.json()


def test_a_listed_channel_with_the_same_messages_is_suggested() -> None:
    api, user = _app_with_a_listed_channel()
    body = _get(api, user, "/suggestions")
    assert isinstance(body, dict)
    [suggestion] = body["channels"]
    assert suggestion["handle"] == "@listed_news"
    assert suggestion["sharedCount"] == 2
    assert suggestion["withChannels"] == ["@my_news"]
    assert (suggestion["note"], suggestion["sourceUrl"]) == ("Note", "https://x.md")
    # Both halves stay off the account's list, and only shared messages of its channels are kept.
    assert [c["handle"] for c in _get(api, user, "/watchlist")] == ["@my_news"]  # type: ignore[attr-defined]
    assert len(_get(api, user, "/groups")) == 2  # type: ignore[arg-type]


def test_listed_channels_alone_create_no_alerts() -> None:
    api = ApiHarness()
    api.directory_entries.extend(
        [DirectoryChannel("@listed_news", "News"), DirectoryChannel("@other_listed", "News")]
    )
    api.publish(post("listed_news", 1, NATO), post("other_listed", 1, NATO))
    user = api.register("ana_test")
    api.publish(post("my_news", 1, ELSEWHERE))
    api.add(user, "my_news")
    assert _get(api, user, "/alerts") == []
    assert _get(api, user, "/groups") == []


def test_adding_a_suggested_channel_removes_the_suggestion() -> None:
    api, user = _app_with_a_listed_channel()
    api.add(user, "listed_news")
    body = _get(api, user, "/suggestions")
    assert isinstance(body, dict)
    assert body["channels"] == []


def test_the_built_in_list_has_no_duplicates_and_cites_what_it_claims() -> None:
    handles = [c.handle.lower() for c in CHANNELS]
    assert len(handles) == len(set(handles))
    assert all(c.handle.startswith("@") for c in CHANNELS)
    assert all(bool(c.note) == bool(c.source_url) for c in CHANNELS)
