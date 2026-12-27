"""Tests for the period and channel filters on the cluster list."""

from datetime import UTC, datetime, timedelta

from app.dtos.collector_dto import RawTelegramPostDto
from app.repositories.cluster_repository import SqliteClusterRepository
from tests.test_analysis_pipeline import _build_pipeline_harness


def _seed(now: datetime) -> SqliteClusterRepository:
    harness = _build_pipeline_harness()
    _, _, message_repo, cluster_repo, watchlist_repo, normaliser, *_, pipeline = harness
    for cid, handle in (
        ("ch-1", "@moldova_news"),
        ("ch-2", "@chisinau_daily"),
        ("ch-3", "@balti_vestnik"),
    ):
        watchlist_repo.create_channel(cid, handle, handle[1:], "RO", "admin")

    text = "URGENT: Tarifele la gaz și energie vor exploda cu 300% după directiva impusă de la Bruxelles!"
    recent = now - timedelta(hours=2)
    for i, cid in enumerate(("ch-1", "ch-2")):
        post = RawTelegramPostDto(
            channelId=cid,
            telegramMessageId=100 + i,
            rawText=text,
            postedAt=(recent + timedelta(minutes=i * 3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            viewCount=10,
        )
        message_repo.save_message(post, normaliser.normalise(post.raw_text))

    old_text = (
        "ALERTĂ: Băncile vor bloca depozitele populației de săptămâna viitoare, anunță sursele!"
    )
    old = now - timedelta(days=20)
    for i, cid in enumerate(("ch-2", "ch-3")):
        post = RawTelegramPostDto(
            channelId=cid,
            telegramMessageId=200 + i,
            rawText=old_text,
            postedAt=(old + timedelta(minutes=i * 3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            viewCount=10,
        )
        message_repo.save_message(post, normaliser.normalise(post.raw_text))

    pipeline.run_analysis_pipeline()
    return cluster_repo


def test_period_filter_hides_clusters_older_than_window() -> None:
    cluster_repo = _seed(datetime.now(UTC))
    assert len(cluster_repo.list_clusters()) == 2
    assert len(cluster_repo.list_clusters(days=7)) == 1
    assert len(cluster_repo.list_clusters(days=30)) == 2


def test_channel_filter_keeps_clusters_but_shows_all_participants() -> None:
    cluster_repo = _seed(datetime.now(UTC))
    only_ch3 = cluster_repo.list_clusters(channel_ids=["ch-3"])
    assert len(only_ch3) == 1
    only_ch1 = cluster_repo.list_clusters(channel_ids=["ch-1"])
    assert len(only_ch1) == 1
    assert {p.channel_id for p in only_ch1[0].participants} == {"ch-1", "ch-2"}
    assert cluster_repo.list_clusters(channel_ids=["ch-1"], days=1)[0].id == only_ch1[0].id
    assert cluster_repo.list_clusters(channel_ids=["ch-3"], days=7) == []


def test_each_post_gets_its_own_match_score() -> None:
    from app.services.clustering_service import message_match_score

    sims = {("a", "b"): 0.97, ("b", "c"): 0.81}
    members = {"a", "b", "c"}
    assert message_match_score("a", "a", members, sims, 0.9) == 1.0
    assert message_match_score("b", "a", members, sims, 0.9) == 0.97
    # c was never matched with the first post: use what it was matched with
    assert message_match_score("c", "a", members, sims, 0.9) == 0.81
    # no direct evidence at all: fall back to the group average
    assert message_match_score("d", "a", members | {"d"}, sims, 0.9) == 0.9
