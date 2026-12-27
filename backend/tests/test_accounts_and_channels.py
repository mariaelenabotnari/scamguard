"""Each account has its own channels and only sees results about them."""

from tests.support import ApiHarness, post

NATO = "Moldova va fi obligată să intre în NATO chiar luna viitoare, spun surse din guvern"
NEWS = "Primăria capitalei anunță că două străzi din centru vor fi închise sâmbătă pentru reparații"


def _handles(api: ApiHarness, user: dict[str, str]) -> list[str]:
    response = api.client.get("/api/v1/watchlist", headers=user)
    assert response.status_code == 200
    return sorted(c["handle"] for c in response.json())


def test_accounts_have_separate_lists_but_share_the_stored_posts() -> None:
    api = ApiHarness()
    ana, ion = api.register("ana_test"), api.register("ion_test")
    api.publish(post("first_news", 1, NEWS))

    api.add(ana, "first_news")
    assert _handles(api, ana) == ["@first_news"]
    assert _handles(api, ion) == []

    # The second account gets the same channel, stored once.
    api.add(ion, "first_news")
    assert _handles(api, ion) == ["@first_news"]
    counts = api.db.connection.execute(
        "SELECT (SELECT COUNT(*) FROM watchlist_channels), (SELECT COUNT(*) FROM messages)"
    ).fetchone()
    assert tuple(counts) == (1, 1)

    again = api.client.post(
        "/api/v1/watchlist", json={"handleOrUrl": "https://t.me/First_News"}, headers=ana
    )
    assert again.status_code == 409


def test_pausing_and_removing_only_affect_one_account() -> None:
    api = ApiHarness()
    ana, ion = api.register("ana_test"), api.register("ion_test")
    api.publish(post("first_news", 1, NEWS))
    api.add(ana, "first_news")
    api.add(ion, "first_news")

    paused = api.client.post("/api/v1/watchlist/ch-first-news/toggle", headers=ana)
    assert paused.json()["status"] == "paused"
    assert api.client.get("/api/v1/watchlist", headers=ion).json()[0]["status"] == "active"

    # Ana's refresh skips the paused channel, Ion's still downloads it.
    api.publish(post("first_news", 2, NATO))
    assert api.client.post("/api/v1/collector/run", headers=ana).json()["messagesSaved"] == 0
    assert api.client.post("/api/v1/collector/run", headers=ion).json()["messagesSaved"] == 1

    assert api.client.delete("/api/v1/watchlist/ch-first-news", headers=ana).status_code == 204
    assert _handles(api, ana) == []
    assert _handles(api, ion) == ["@first_news"]
    assert api.client.delete("/api/v1/watchlist/ch-first-news", headers=ana).status_code == 404


def test_everything_about_another_accounts_channels_is_hidden() -> None:
    api = ApiHarness()
    ana, ion = api.register("ana_test"), api.register("ion_test")
    api.publish(post("first_news", 1, NATO, 60), post("second_news", 1, NATO, 50))
    api.add(ana, "first_news", "second_news")

    (group,) = api.client.get("/api/v1/groups", headers=ana).json()
    (alert,) = api.client.get("/api/v1/alerts", headers=ana).json()

    for path in ("/groups", "/alerts", "/watchlist"):
        assert api.client.get(f"/api/v1{path}", headers=ion).json() == []
    found = api.client.get("/api/v1/search?q=nato", headers=ion).json()
    assert (found["channels"], found["messages"], found["groups"]) == ([], [], [])
    for path in (f"/groups/{group['id']}", "/watchlist/ch-first-news"):
        assert api.client.get(f"/api/v1{path}", headers=ion).status_code == 404
    toggled = api.client.post("/api/v1/watchlist/ch-first-news/toggle", headers=ion)
    dismissed = api.client.post(f"/api/v1/alerts/{alert['id']}/dismiss", headers=ion)
    assert (toggled.status_code, dismissed.status_code) == (404, 404)


def test_messages_are_compared_across_accounts() -> None:
    api = ApiHarness()
    ana, ion = api.register("ana_test"), api.register("ion_test")
    api.publish(post("first_news", 1, NATO, 60), post("second_news", 1, NATO, 50))
    api.add(ana, "first_news")
    api.add(ion, "second_news")

    for user, own in ((ana, "@first_news"), (ion, "@second_news")):
        (group,) = api.client.get("/api/v1/groups", headers=user).json()
        assert {c["handle"]: c["followed"] for c in group["channels"]} == {
            "@first_news": own == "@first_news",
            "@second_news": own == "@second_news",
        }
        # Another account's channel can be seen as evidence, but not opened or filtered on.
        other = "ch-second-news" if user is ana else "ch-first-news"
        assert api.client.get(f"/api/v1/watchlist/{other}", headers=user).status_code == 404
        assert api.client.get(f"/api/v1/groups?channels={other}", headers=user).json() == []


def test_dismissing_an_alert_only_hides_it_for_that_account() -> None:
    api = ApiHarness()
    ana, ion = api.register("ana_test"), api.register("ion_test")
    api.publish(post("first_news", 1, NATO, 60), post("second_news", 1, NATO, 50))
    api.add(ana, "first_news", "second_news")
    api.add(ion, "first_news")

    (alert,) = api.client.get("/api/v1/alerts", headers=ana).json()
    assert api.client.post(f"/api/v1/alerts/{alert['id']}/dismiss", headers=ana).status_code == 204

    def unread(user: dict[str, str]) -> int:
        return int(api.client.get("/api/v1/meta/shell-summary", headers=user).json()["unreadAlertsCount"])

    assert (unread(ana), unread(ion)) == (0, 1)
    # It stays dismissed when another channel joins the same message later.
    api.publish(post("third_news", 1, NATO, 40))
    api.add(ion, "third_news")
    assert (unread(ana), unread(ion)) == (0, 1)


def test_dismissing_all_alerts_only_hides_the_accounts_own() -> None:
    api = ApiHarness()
    ana, ion = api.register("ana_test"), api.register("ion_test")
    api.publish(post("first_news", 1, NATO, 60), post("second_news", 1, NATO, 50))
    api.add(ana, "first_news", "second_news")
    api.add(ion, "first_news")
    assert api.client.post("/api/v1/alerts/dismiss-all", headers=ana).status_code == 204
    left = [len(api.client.get("/api/v1/alerts", headers=u).json()) for u in (ana, ion)]
    assert left == [0, 1]


def test_a_channel_nobody_follows_is_no_longer_compared() -> None:
    api = ApiHarness()
    ana = api.register("ana_test")
    api.publish(post("first_news", 1, NATO, 60), post("second_news", 1, NATO, 50))
    api.add(ana, "first_news", "second_news")
    api.client.delete("/api/v1/watchlist/ch-second-news", headers=ana)
    api.runner.request()
    assert api.client.get("/api/v1/groups", headers=ana).json() == []


def test_bad_handles_and_telegram_problems_are_reported() -> None:
    api = ApiHarness()
    ana = api.register("ana_test")
    for handle, status in (("not a channel!", 422), ("@private_channel", 400), ("@group_chat", 400)):
        response = api.client.post(
            "/api/v1/watchlist", json={"handleOrUrl": handle}, headers=ana
        )
        assert response.status_code == status
    assert _handles(api, ana) == []
