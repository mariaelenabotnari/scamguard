"""The risk score: what raises it, what doesn't, and how it is explained."""

from app.dtos.watchlist_dto import ChannelRiskDto
from app.services.risk_score import SharedMessage, score_channels


def _message(channels: dict[str, int], flagged: bool | None, narrative: str = "eu_nato_west") -> SharedMessage:
    by = None if flagged is None else frozenset(channels if flagged else ())
    return SharedMessage(channels, dict.fromkeys(channels, 1), by, narrative if flagged else None)


def _score(messages: list[SharedMessage], posts: int = 100) -> ChannelRiskDto:
    names = {"a": "@a", "b": "@b", "c": "@c"}
    return score_channels({"a": posts}, messages, names)["a"]


def test_a_channel_pushing_narratives_with_the_same_partner_is_high_risk() -> None:
    risk = _score([_message({"a": 0, "b": 120}, True) for _ in range(5)], posts=10)
    assert (risk.score, risk.band) == (100, "high")
    assert "5 of 5 messages" in risk.summary
    assert "@b posted 5 of them too" in risk.summary
    assert risk.main_narrative == "eu_nato_west"
    assert (risk.shared_posts_count, risk.flagged_posts_count) == (5, 5)
    assert (risk.top_partner, risk.top_partner_count, risk.typical_gap_seconds) == ("@b", 5, 120)


def test_copying_ordinary_news_all_day_stays_low() -> None:
    risk = _score([_message({"a": 0, "b": 30, "c": 60}, False) for _ in range(60)])
    assert risk.score == 15
    assert risk.band == "low"
    assert "none of them" in risk.summary


def test_a_few_flags_among_hundreds_of_news_items_are_not_a_high_risk() -> None:
    news = [_message({"a": 0, "b": 7200, "c": 60}, False)] * 200
    risk = _score([*news, *[_message({"a": 0, f"x{i}": 20_000}, True) for i in range(6)]], 600)
    assert risk.band == "low"


def test_one_flagged_message_is_not_enough_for_a_warning() -> None:
    risk = _score([_message({"a": 0, "b": 30}, True)])
    assert risk.band == "low"
    assert risk.points.partners == 0
    assert (risk.top_partner, risk.typical_gap_seconds) == (None, 30)


def test_more_flagged_messages_never_lower_the_score() -> None:
    scores = [_score([_message({"a": 0, "b": 60}, True)] * n).score for n in range(8)]
    assert scores == sorted(scores)


def test_slow_copies_count_less_than_fast_ones() -> None:
    fast = _score([_message({"a": 0, "b": 60}, True)] * 3)
    slow = _score([_message({"a": 0, "b": 90_000}, True)] * 3)
    assert fast.points.speed == 15
    assert slow.points.speed == 0


def test_the_parts_add_up_and_unknown_is_said_openly() -> None:
    risk = _score([_message({"a": 0, "b": 600}, True)] * 4)
    points = risk.points
    assert risk.score == points.narratives + points.partners + points.speed + points.shared_posts

    assert _score([], posts=0).band == "unknown"
    unchecked = _score([_message({"a": 0, "b": 60}, None)])
    assert unchecked.band == "unknown"
    assert "no detection model is installed" in unchecked.summary


def test_a_channel_is_not_blamed_for_another_channels_version_of_the_story() -> None:
    times = {"a": 0, "b": 60}
    slanted = SharedMessage(times, dict.fromkeys(times, 1), frozenset({"b"}), "eu_nato_west")
    risks = score_channels({"a": 100, "b": 100}, [slanted] * 5, {"a": "@a", "b": "@b"})
    assert (risks["a"].flagged_groups_count, risks["a"].points.narratives) == (0, 0)
    assert (risks["b"].flagged_groups_count, risks["b"].points.narratives) == (5, 50)
    assert risks["b"].points.partners == 0  # nobody else pushed the narrative
