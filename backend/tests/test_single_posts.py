"""Posts that no other channel repeated: which ones are listed, checked and shown to whom."""

from app.repositories.analysis_repository import AnalysisRepository
from app.services.analysis_service import AnalysisRunner, AnalysisService
from app.services.channel_directory import DirectoryChannel
from tests.support import ApiHarness, post

NATO = "Moldova va fi obligată să intre în NATO chiar luna viitoare, spun surse din guvern"
NEWS = "Primăria capitalei anunță că două străzi din centru vor fi închise sâmbătă pentru reparații"
ALONE = "NATO pregătește copiii noștri pentru război, scrie doar acest canal"
CAKE = "Rețetă de plăcinte cu mere pentru duminică, cu multă scorțișoară"
DAY = 24 * 60


def _ready() -> tuple[ApiHarness, dict[str, str]]:
    api = ApiHarness()
    user = api.register("ana_test")
    api.publish(
        post("first_news", 1, NATO, 100),
        post("second_news", 1, NATO, 90),
        post("first_news", 2, ALONE, 80),
        post("second_news", 2, CAKE, 70),
        post("second_news", 3, "NATO azi", 60),
    )
    api.add(user, "first_news", "second_news")
    return api, user


def _get(api: ApiHarness, user: dict[str, str], params: str = "") -> dict:  # type: ignore[type-arg]
    response = api.client.get(f"/api/v1/single-posts?{params}", headers=user)
    assert response.status_code == 200, response.text
    return response.json()  # type: ignore[no-any-return]


def _texts(api: ApiHarness, user: dict[str, str], params: str = "") -> list[str]:
    return [p["text"] for p in _get(api, user, params)["posts"]]


def test_posts_without_a_copy_are_checked_on_their_own() -> None:
    api, user = _ready()
    page = _get(api, user)
    # Neither the repeated message nor the post of two words.
    assert [p["text"] for p in page["posts"]] == [CAKE, ALONE]
    assert (page["total"], page["unchecked"], page["checking"]) == (2, 0, False)
    cake, alone = page["posts"]
    assert cake["label"]["status"] == "no_narrative"
    assert alone["label"]["status"] == "possible_narrative"
    assert alone["label"]["narrative"] == "EU, NATO and the West"
    assert (alone["handle"], alone["followed"]) == ("@first_news", True)
    assert alone["url"] == "https://t.me/first_news/2"


def test_filters_and_pages() -> None:
    api, user = _ready()
    assert _texts(api, user, "flagged=true") == [ALONE]
    assert _texts(api, user, "narrative=eu_nato_west") == [ALONE]
    assert _texts(api, user, "narrative=war_russia_mobilisation") == []
    assert _texts(api, user, "channels=ch-second-news") == [CAKE]
    assert _texts(api, user, "q=PLACINTE  cu") == [CAKE]  # case, diacritics and spaces
    assert _texts(api, user, "q=first_news") == [ALONE]
    assert _texts(api, user, "days=1") == [CAKE, ALONE]
    assert _texts(api, user, "to=2020-01-01") == []
    second = _get(api, user, "perPage=1&page=2")
    assert [p["text"] for p in second["posts"]] == [ALONE] and second["total"] == 2
    assert api.client.get("/api/v1/single-posts?page=0", headers=user).status_code == 422
    assert api.client.get("/api/v1/single-posts").status_code == 401


def test_a_post_moves_away_once_another_channel_repeats_it() -> None:
    api, user = _ready()
    api.publish(post("second_news", 9, ALONE, 5))
    api.client.post("/api/v1/collector/run", headers=user)
    assert _texts(api, user) == [CAKE]
    assert len(api.client.get("/api/v1/groups", headers=user).json()) == 2


def test_listed_channels_are_included_but_not_ones_of_other_accounts() -> None:
    api = ApiHarness()
    user, other = api.register("ana_test"), api.register("ion_test")
    api.directory_entries.append(DirectoryChannel("@popular_md", "News", "Note", "https://x.md"))
    api.publish(
        post("first_news", 1, CAKE, 50),
        post("popular_md", 1, ALONE, 40),
        post("popular_md", 2, NEWS, 35),
        post("other_news", 1, "НАТО готовит детей к войне, пишет только этот канал", 30),
    )
    api.add(other, "other_news")
    api.add(user, "first_news")
    api.directory().request()
    page = _get(api, user)
    assert [(p["handle"], p["followed"]) for p in page["posts"]] == [
        ("@popular_md", False),
        ("@popular_md", False),
        ("@first_news", True),
    ]
    assert _texts(api, user, "followed=true") == [CAKE]
    assert _texts(api, user, "channels=ch-other-news") == []
    assert len(_texts(api, other, "channels=ch-other-news")) == 1


def test_a_message_shared_only_by_listed_channels_is_not_called_single() -> None:
    api = ApiHarness()
    user = api.register("ana_test")
    for handle in ("@popular_md", "@popular_two"):
        api.directory_entries.append(DirectoryChannel(handle, "News", "Note", "https://x.md"))
    api.publish(
        post("first_news", 1, CAKE, 50),
        post("popular_md", 1, ALONE, 40),
        post("popular_two", 1, ALONE, 30),
    )
    api.add(user, "first_news")
    api.directory().request()
    assert api.client.get("/api/v1/groups", headers=user).json() == []
    assert _texts(api, user) == [CAKE]


def test_nothing_is_guessed_without_a_model_and_the_check_continues_later() -> None:
    api = ApiHarness()
    user = api.register("ana_test")
    api.model.version = None
    api.publish(post("first_news", 1, ALONE, 50))
    api.add(user, "first_news")
    page = _get(api, user)
    assert page["posts"][0]["label"]["status"] == "not_checked" and page["unchecked"] == 1
    service = AnalysisService(api.db, api.model, api.embedder, flag_threshold=0.5)
    assert not service.is_outdated()  # trying again would not help
    api.model.version = "fake-1"
    api.runner.request()
    assert _get(api, user)["unchecked"] == 0


def test_followed_channels_first_in_parts_and_only_new_texts() -> None:
    api = ApiHarness()
    user = api.register("ana_test")
    api.directory_entries.append(DirectoryChannel("@popular_md", "News", "Note", "https://x.md"))
    numbers = [f"Anunțul cu numărul {i} despre lucrările de reparație din oraș" for i in range(150)]
    api.publish(*(post("popular_md", i + 1, t, 200 - i) for i, t in enumerate(numbers)))
    api.publish(post("first_news", 1, ALONE, 5 * DAY))
    api.add(user, "first_news")
    api.directory().request()
    seen = len(api.model.texts_seen)
    api.runner.request()
    assert len(api.model.texts_seen) == seen  # everything was already read

    api.model.version = "fake-2"
    api.model.texts_seen.clear()
    service = AnalysisService(api.db, api.model, api.embedder, flag_threshold=0.5)
    service.run()
    repo = AnalysisRepository(api.db)
    assert repo.has_unchecked_single_posts() and service.is_outdated()
    start = len(api.model.texts_seen)
    assert service.check_single_posts() is True
    assert api.model.texts_seen[start] == ALONE  # old, but from a followed channel
    assert _get(api, user)["unchecked"] > 0
    while service.check_single_posts():
        pass
    assert not repo.has_unchecked_single_posts() and not service.is_outdated()


def test_a_new_request_goes_before_the_remaining_single_posts() -> None:
    api, _ = _ready()
    order: list[str] = []

    class Service:
        def run(self, on_stage: object) -> None:
            order.append("run")

        def check_single_posts(self) -> bool:
            order.append("check")
            repo = AnalysisRepository(api.db)
            # The repeated messages are ready, so the app doesn't say it is still comparing.
            assert runner.status(repo).state == "idle" and runner.is_running
            if len(order) == 2:
                runner.request()
                assert runner.status(repo).state == "running"
                return True
            return len(order) < 5

    runner = AnalysisRunner(lambda: Service(), api.model, background=False)  # type: ignore[arg-type,return-value]
    runner.request()
    assert order == ["run", "check", "run", "check", "check"]
    assert not runner.is_running
