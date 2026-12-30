"""A channel's 0-100 risk score, from the messages it shares with other channels.

The score measures one thing: how much a channel takes part in several channels pushing the same
possible disinformation narrative. Ordinary news that many channels copy barely counts (15 points
at most), because sharing news is normal.

    narratives   0-50  shared messages that match a narrative in its own wording: full at 5, if they are at
                       least a quarter of what the channel shares (a busy news channel always has
                       a few, and about a third of the labels are wrong)
    partners     0-20  the same other channel shares them again and again, full at 5 times
    speed        0-15  how soon after (or before) another channel they appear
    shared posts 0-15  part of all the channel's posts that other channels also posted, full at 30%
"""

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import sqrt
from statistics import median

from app.dtos.watchlist_dto import ChannelRiskDto, RiskBand, RiskPointsDto

HIGH_FROM = 70
MEDIUM_FROM = 40
FULL_NARRATIVES = 5
FULL_NARRATIVE_PART = 0.25
FULL_PARTNER_REPEATS = 5
FULL_SHARED_PART = 0.30
SPEED_POINTS = ((5 * 60, 15), (30 * 60, 10), (2 * 3600, 5))


@dataclass(frozen=True)
class SharedMessage:
    """One group: when each channel first posted it."""

    first_post_at: dict[str, int]  # channel id -> epoch seconds
    posts_by_channel: dict[str, int]
    # Channels whose own version matches a narrative; None when nothing was checked. Channels word
    # the same story differently, and a neutral report isn't blamed for another channel's version.
    flagged_channels: frozenset[str] | None
    narrative: str | None = None


def _counted(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def gap_text(seconds: float) -> str:
    if seconds < 90:
        return "about a minute"
    if seconds < 90 * 60:
        return f"about {round(seconds / 60)} minutes"
    hours = round(seconds / 3600)
    return f"about {_counted(hours, 'hour')}"


def score_channels(
    posts_per_channel: dict[str, int],
    messages: Iterable[SharedMessage],
    channel_names: dict[str, str],
) -> dict[str, ChannelRiskDto]:
    by_channel: dict[str, list[SharedMessage]] = defaultdict(list)
    for message in messages:
        for channel_id in message.first_post_at:
            by_channel[channel_id].append(message)
    return {
        channel_id: _score(channel_id, posts, by_channel[channel_id], channel_names)
        for channel_id, posts in posts_per_channel.items()
    }


def _score(
    channel_id: str, posts: int, shared: Sequence[SharedMessage], names: dict[str, str]
) -> ChannelRiskDto:
    flagged = [m for m in shared if m.flagged_channels and channel_id in m.flagged_channels]
    flagged_part = len(flagged) / len(shared) if shared else 0.0
    narratives = round(
        50
        * min(1.0, len(flagged) / FULL_NARRATIVES)
        * sqrt(min(1.0, flagged_part / FULL_NARRATIVE_PART))
    )

    partners = Counter(
        c for m in flagged for c in m.flagged_channels or () if c != channel_id
    )
    top_partner, times = min(partners.items(), key=lambda p: (-p[1], p[0])) if partners else ("", 0)
    # Sharing one message with a channel is a coincidence; only repeats count.
    partner_points = round(20 * min(1.0, max(0, times - 1) / (FULL_PARTNER_REPEATS - 1)))

    gaps = [
        min(abs(t - m.first_post_at[channel_id]) for c, t in m.first_post_at.items() if c != channel_id)
        for m in flagged
    ]
    gap = median(gaps) if gaps else None
    speed = (
        next((points for limit, points in SPEED_POINTS if gap <= limit), 0) if gap is not None else 0
    )

    shared_posts = sum(m.posts_by_channel[channel_id] for m in shared)
    shared_part = shared_posts / posts if posts else 0.0
    shared_points = round(15 * min(1.0, shared_part / FULL_SHARED_PART))

    points = RiskPointsDto(
        narratives=narratives,
        partners=partner_points,
        speed=speed,
        shared_posts=shared_points,
    )
    score = narratives + partner_points + speed + shared_points
    topics = Counter(m.narrative for m in flagged if m.narrative)
    unchecked = any(m.flagged_channels is None for m in shared)

    band: RiskBand
    if not posts or unchecked:
        band = "unknown"
    elif score >= HIGH_FROM:
        band = "high"
    elif score >= MEDIUM_FROM:
        band = "medium"
    else:
        band = "low"

    if not posts:
        summary = "No posts from the last 30 days."
    elif not shared:
        summary = f"None of its {_counted(posts, 'post')} appeared in another channel you can compare with."
    elif unchecked:
        summary = (
            f"{_counted(len(shared), 'message')} also appeared in other channels. "
            "They weren't checked for disinformation because no detection model is installed."
        )
    elif not flagged:
        summary = (
            f"{_counted(len(shared), 'message')} also appeared in other channels, "
            "none of them similar to known disinformation."
        )
    else:
        summary = (
            f"{len(flagged)} of {_counted(len(shared), 'message')} shared with other channels "
            f"{'is' if len(flagged) == 1 else 'are'} possible disinformation "
            "in this channel's wording."
        )
        if times > 1:
            summary += f" {names.get(top_partner, 'One channel')} posted {times} of them too."
        if gap is not None:
            summary += f" Typical time between the posts: {gap_text(gap)}."
    return ChannelRiskDto(
        score=score,
        band=band,
        summary=summary,
        points=points,
        posts_count=posts,
        shared_groups_count=len(shared),
        flagged_groups_count=len(flagged),
        main_narrative=min(topics, key=lambda n: (-topics[n], n)) if topics else None,
        shared_posts_count=shared_posts,
        flagged_posts_count=sum(m.posts_by_channel[channel_id] for m in flagged),
        top_partner=names.get(top_partner) if times > 1 else None,
        top_partner_count=times if times > 1 else 0,
        typical_gap_seconds=round(gap) if gap is not None else None,
    )
