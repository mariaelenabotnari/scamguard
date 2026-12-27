"""Timestamps: stored in UTC, shown in Chisinau time."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

CHISINAU = ZoneInfo("Europe/Chisinau")


def to_epoch(iso: str) -> int:
    """Seconds since 1970 of a stored timestamp; one without a time zone is UTC."""
    parsed = datetime.fromisoformat(iso.strip())
    return int((parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)).timestamp())


def display_time(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, CHISINAU).strftime("%Y-%m-%d %H:%M:%S")
