"""Channel profiles must be built from real cluster data only, never canned examples."""

from app.dtos.collector_dto import RawTelegramPostDto
from app.services.scoring_service import ScoringService
from tests.test_analysis_pipeline import _build_pipeline_harness

TEXT = (
    "URGENT: Tarifele la gaz și energie vor exploda cu 300% după directiva impusă de la Bruxelles!"
)


def _setup() -> ScoringService:
    harness = _build_pipeline_harness()
    _, _, message_repo, _, watchlist_repo, normaliser, _, scoring_service, _, pipeline = harness
    for cid, handle in (
        ("ch-1", "@first_news"),
        ("ch-2", "@second_news"),
        ("ch-quiet", "@quiet_channel"),
    ):
        watchlist_repo.create_channel(cid, handle, handle[1:].title(), "RO", "tester")
    for i, cid in enumerate(("ch-1", "ch-2")):
        post = RawTelegramPostDto(
            channelId=cid,
            telegramMessageId=10 + i,
            rawText=TEXT,
            postedAt=f"2026-12-20T10:0{i * 4}:00Z",
            viewCount=1,
        )
        message_repo.save_message(post, normaliser.normalise(post.raw_text))
    other = RawTelegramPostDto(
        channelId="ch-quiet",
        telegramMessageId=99,
        rawText="Meciul de fotbal de mâine a fost amânat din cauza vremii nefavorabile.",
        postedAt="2026-12-20T09:00:00Z",
        viewCount=1,
    )
    message_repo.save_message(other, normaliser.normalise(other.raw_text))
    pipeline.run_analysis_pipeline()
    return scoring_service


def test_channel_without_clusters_shows_nothing_invented() -> None:
    detail = _setup().get_channel_detail("ch-quiet")
    assert detail.joined_clusters == []
    assert detail.co_moving_channels == []
    assert detail.score_history == []


def test_channel_with_clusters_shows_its_own_real_peers_and_delays() -> None:
    scoring = _setup()
    first = scoring.get_channel_detail("ch-1")
    second = scoring.get_channel_detail("ch-2")

    assert len(first.joined_clusters) == 1
    assert first.joined_clusters[0].delay_seconds == 0  # posted first
    assert second.joined_clusters[0].delay_seconds == 240  # four minutes later
    assert [p.channel_id for p in first.co_moving_channels] == ["ch-2"]
    assert first.co_moving_channels[0].handle == "@second_news"
    assert first.co_moving_channels[0].shared_clusters_count == 1
    assert "2026-11" not in first.joined_clusters[0].posted_at
    assert all("peer-" not in p.channel_id for p in first.co_moving_channels)
