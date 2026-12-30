"""The time an account wants to look at: the last days, or from one date to another."""

import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from datetime import time as clock

from app.services.time_format import CHISINAU

_NO_END = 2**53


@dataclass(frozen=True)
class Period:
    """`since` counts, `until` doesn't. Seconds since 1970; without values it is all time."""

    since: int = 0
    until: int = _NO_END

    @staticmethod
    def last_days(days: int) -> "Period":
        return Period(since=int(time.time()) - days * 86_400)

    @staticmethod
    def between(first: date | None, last: date | None) -> "Period":
        """Whole days in Chisinau time, both dates included. A missing date leaves that side open."""
        return Period(
            since=_midnight(first) if first else 0,
            until=_midnight(last + timedelta(days=1)) if last else _NO_END,
        )


ALL_TIME = Period()


def _midnight(day: date) -> int:
    return int(datetime.combine(day, clock.min, CHISINAU).timestamp())
