"""From collected posts to groups, labels, risk scores, alerts, search and export."""

import importlib.util
import threading
from pathlib import Path

from app.core.errors import AppError
from app.db.database import DatabaseManager
from app.repositories.analysis_repository import AnalysisRepository
from app.services.analysis_service import AnalysisRunner, AnalysisService
from app.services.narrative_model import NarrativeModel, clean_for_model
from app.services.telegram_client import UnconfiguredTelegramClientAdapter
from tests.support import ApiHarness, FakeNarrativeModel, post

NATO = "Moldova va fi obligată să intre în NATO chiar luna viitoare, spun surse din guvern"
NEWS = "Primăria capitalei anunță că două străzi din centru vor fi închise sâmbătă pentru reparații"


def _ready() -> tuple[ApiHarness, dict[str, str]]:
    api = ApiHarness()
    user = api.register("ana_test")
    api.publish(
        post("first_news", 1, NATO, 100),
        post("first_news", 2, NEWS, 90),
        post("second_news", 7, f"URGENT! {NATO}. Distribuie!", 95),
        post("second_news", 8, NEWS, 30),
        post("third_news", 3, "Rețetă de plăcinte cu mere pentru duminică, cu multă scorțișoară", 20),
    )
    api.add(user, "first_news", "second_news", "third_news")
    return api, user


def test_the_same_message_is_grouped_labelled_and_compared() -> None:
    api, user = _ready()
    groups = api.client.get("/api/v1/groups", headers=user).json()
    assert [g["label"]["status"] for g in groups] == ["no_narrative", "possible_narrative"]

    flagged = groups[1]
    assert flagged["label"]["narrative"] == "EU, NATO and the West"
    assert flagged["matchKind"] == "near"
    assert [(c["handle"], c["delaySeconds"]) for c in flagged["channels"]] == [
        ("@first_news", 0),
        ("@second_news", 300),
    ]

    detail = api.client.get(f"/api/v1/groups/{flagged['id']}", headers=user).json()
    original, copy = detail["posts"]
    assert original["text"] == NATO and original["matchKind"] is None
    assert copy["url"] == "https://t.me/second_news/7"
    changed = [t["text"].strip() for t in copy["diff"] if t["isChanged"]]
    assert changed[0] == "URGENT!"
    assert "".join(t["text"] for t in copy["diff"]) == copy["text"]


def test_group_filters() -> None:
    api, user = _ready()

    def count(params: str) -> int:
        response = api.client.get(f"/api/v1/groups?{params}", headers=user)
        assert response.status_code == 200, response.text
        return len(response.json())

    assert count("flagged=true") == 1
    assert count("narrative=eu_nato_west") == 1
    assert count("narrative=war_russia_mobilisation") == 0
    assert count("channels=ch-third-news") == 0
    assert count("channels=ch-third-news,ch-first-news") == 2
    assert count("q=PRIMARIA") == 1  # case and diacritics don't matter
    assert count("days=1") == 2


def test_risk_profile_and_alert_of_a_channel() -> None:
    api, user = _ready()
    channels = {c["handle"]: c for c in api.client.get("/api/v1/watchlist", headers=user).json()}
    risk = channels["@first_news"]["risk"]
    assert risk["sharedGroupsCount"] == 2 and risk["flaggedGroupsCount"] == 1
    assert risk["score"] == sum(risk["points"].values()) > 0
    assert channels["@third_news"]["risk"]["score"] == 0

    detail = api.client.get("/api/v1/watchlist/ch-first-news", headers=user).json()
    (partner,) = detail["partners"]
    assert (partner["handle"], partner["sharedGroupsCount"]) == ("@second_news", 2)
    assert [p["score"] for p in detail["history"]] == [risk["score"]]
    assert len(detail["groups"]) == 2

    (alert,) = api.client.get("/api/v1/alerts", headers=user).json()
    assert alert["group"]["label"]["status"] == "possible_narrative"
    assert alert["severity"] == "medium"
    assert api.client.get("/api/v1/alerts?severity=high", headers=user).json() == []


def test_reworded_posts_are_grouped_and_models_only_see_new_texts() -> None:
    api = ApiHarness()
    user = api.register("ana_test")
    api.publish(
        post("first_news", 1, "Premierul #demisie a anunțat că pleacă din funcție la finalul acestei luni", 60),
        post("second_news", 1, "Глава правительства #demisie сообщил о своём уходе с поста до конца месяца", 50),
    )
    api.add(user, "first_news", "second_news")
    (group,) = api.client.get("/api/v1/groups", headers=user).json()
    assert group["matchKind"] == "reworded"

    seen = (len(api.model.texts_seen), len(api.embedder.texts_seen))
    api.runner.request()
    assert (len(api.model.texts_seen), len(api.embedder.texts_seen)) == seen
    # A newly installed model labels everything again.
    api.model.version = "fake-2"
    api.runner.request()
    assert len(api.model.texts_seen) == seen[0] * 2


def test_group_keeps_its_address_when_an_earlier_copy_turns_up() -> None:
    api = ApiHarness()
    user = api.register("ana_test")
    api.publish(
        post("first_news", 1, NATO, 60),
        post("second_news", 1, NATO, 50),
        post("third_news", 1, NATO, 70),
    )
    api.add(user, "first_news", "second_news")
    (before,) = api.client.get("/api/v1/groups", headers=user).json()
    api.add(user, "third_news")
    (after,) = api.client.get("/api/v1/groups", headers=user).json()
    assert before["id"] == after["id"]
    assert [c["handle"] for c in after["channels"]][0] == "@third_news"


def test_without_a_model_nothing_is_labelled_or_guessed() -> None:
    api = ApiHarness()
    api.model.version = None
    api.embedder.available = False
    user = api.register("ana_test")
    api.publish(post("first_news", 1, NATO, 60), post("second_news", 1, NATO, 50))
    api.add(user, "first_news", "second_news")

    (group,) = api.client.get("/api/v1/groups", headers=user).json()
    assert group["label"] == {"status": "not_checked", "narrative": None, "score": None}
    assert api.client.get("/api/v1/alerts", headers=user).json() == []
    channel = api.client.get("/api/v1/watchlist", headers=user).json()[0]
    assert channel["risk"]["band"] == "unknown"
    status = api.client.get("/api/v1/analysis/status", headers=user).json()
    assert status["narrativeModelInstalled"] is False
    assert status["state"] == "idle" and status["lastFinishedAt"]


def test_search_finds_posts_inside_the_accounts_channels() -> None:
    api, user = _ready()
    found = api.client.get("/api/v1/search?q=strazi din  CENTRU", headers=user).json()
    assert {m["handle"] for m in found["messages"]} == {"@first_news", "@second_news"}
    assert len(found["groups"]) == 1
    assert "străzi din centru" in found["messages"][0]["snippet"]
    assert [c["handle"] for c in api.client.get("/api/v1/search?q=third", headers=user).json()["channels"]] == ["@third_news"]
    assert api.client.get("/api/v1/search?q=%20", headers=user).json()["messages"] == []


def test_export_has_the_accounts_own_data_and_no_formulas() -> None:
    api, user = _ready()
    api.publish(
        post("first_news", 9, "=HYPERLINK(1) o frază nouă despre bugetul de stat pentru anul viitor", 10),
        post("second_news", 9, "=HYPERLINK(1) o frază nouă despre bugetul de stat pentru anul viitor", 9),
    )
    api.client.post("/api/v1/collector/run", headers=user)
    groups = api.client.get("/api/v1/export/download?scope=groups&format=csv", headers=user)
    assert "first_news second_news" in groups.text
    assert "possible_narrative" in groups.text
    assert "'=HYPERLINK" in groups.text and ",=HYPERLINK" not in groups.text
    channels = api.client.get("/api/v1/export/download?scope=channels&format=json", headers=user)
    assert {c["handle"] for c in channels.json()} == {"@first_news", "@second_news", "@third_news"}

    other = api.register("ion_test")
    empty = api.client.get("/api/v1/export/download?scope=channels&format=json", headers=other)
    assert empty.json() == []


def test_long_flood_wait_is_reported_and_the_channel_recovers() -> None:
    api = ApiHarness()
    user = api.register("ana_test")
    api.publish(post("first_news", 1, NEWS))
    api.telegram._flood_wait_once["ch-first-news"] = 600
    api.add(user, "first_news")
    channel = api.client.get("/api/v1/watchlist", headers=user).json()[0]
    assert "10 min" in channel["lastError"]

    assert api.client.post("/api/v1/collector/run", headers=user).json()["messagesSaved"] == 1
    channel = api.client.get("/api/v1/watchlist", headers=user).json()[0]
    assert channel["lastError"] is None and channel["status"] == "active"


def test_telegram_not_connected_is_said_plainly() -> None:
    try:
        UnconfiguredTelegramClientAdapter().resolve_channel("@anything_here")
    except AppError as exc:
        assert (exc.status_code, exc.code) == (503, "TELEGRAM_NOT_CONNECTED")
    else:
        raise AssertionError("expected an error")


def test_a_request_during_a_run_starts_one_more_run() -> None:
    entered, release = threading.Event(), threading.Event()
    runs: list[int] = []

    class SlowService:
        def run(self, on_stage: object) -> None:
            runs.append(1)
            entered.set()
            assert release.wait(5)

        def check_single_posts(self) -> bool:
            return False

    model = FakeNarrativeModel()
    runner = AnalysisRunner(lambda: SlowService(), model)  # type: ignore[arg-type,return-value]
    runner.request()
    assert entered.wait(5)
    db = DatabaseManager(":memory:")
    db.run_migrations()
    assert runner.status(AnalysisRepository(db)).state == "running"
    runner.request()
    runner.request()
    release.set()
    for thread in threading.enumerate():
        if thread.name == "analysis":
            thread.join(5)
    assert len(runs) == 2
    assert runner.status(AnalysisRepository(db)).state == "idle"


def test_a_failed_analysis_is_reported_and_the_next_one_works() -> None:
    api, user = _ready()

    def broken(texts: object) -> object:
        raise RuntimeError("sentence model crashed")

    original = api.embedder.embed
    api.embedder.embed = broken  # type: ignore[method-assign,assignment]
    api.publish(post("third_news", 4, f"{NEWS} azi", 5))
    api.client.post("/api/v1/collector/run", headers=user)
    assert api.client.get("/api/v1/analysis/status", headers=user).json()["failed"] is True
    # What was found by comparing the wording is still there.
    assert len(api.client.get("/api/v1/groups", headers=user).json()) == 2
    # Only the first of the two passes was done, so the next start of the app runs it again.
    service = AnalysisService(api.db, api.model, api.embedder, flag_threshold=0.5)
    assert service.is_outdated()

    api.embedder.embed = original  # type: ignore[method-assign]
    api.runner.request()
    assert api.client.get("/api/v1/analysis/status", headers=user).json()["failed"] is False


def test_missing_model_folder_means_no_model(tmp_path: Path) -> None:
    assert NarrativeModel(tmp_path / "nothing").version is None


def test_texts_are_cleaned_like_in_training() -> None:
    path = Path(__file__).resolve().parents[2] / "ml" / "scripts" / "text_clean.py"
    spec = importlib.util.spec_from_file_location("text_clean", path)
    assert spec and spec.loader
    training = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(training)
    for text in (
        "‼️ Știre @canal https://t.me/x/1\nDetalii aici: www.site.md",
        "Text RO ➡️ ok ☀️\n***\nТекст RU",
        "WTF?! subscribe\nПодробнее здесь 🇲🇩 ▶️ 2.5 lei – „citat”",
    ):
        assert clean_for_model(text) == training.clean_telegram_text(text)
