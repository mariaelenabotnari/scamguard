"""Channels, stored once, and the list of channels each account follows."""

import sqlite3
from datetime import UTC, datetime
from typing import Protocol, cast

from app.db.database import DatabaseManager
from app.dtos.watchlist_dto import ChannelLanguage, WatchlistChannelDto, WatchlistStatus


class IWatchlistRepository(Protocol):
    def get_by_id(self, channel_id: str) -> WatchlistChannelDto | None: ...
    def find(
        self, handle: str, telegram_channel_id: int | None = None
    ) -> WatchlistChannelDto | None: ...
    def create_channel(
        self,
        channel_id: str,
        handle: str,
        title: str,
        language: ChannelLanguage,
        subscribers_count: int = 0,
        telegram_channel_id: int | None = None,
    ) -> WatchlistChannelDto: ...
    def update_metadata(
        self, channel_id: str, handle: str, title: str, subscribers_count: int
    ) -> None: ...
    def update_last_collection(
        self, channel_id: str, last_collected_at: str, last_error: str | None = None
    ) -> None: ...
    def mark_in_directory(self, channel_id: str) -> None: ...
    def is_followed(self, channel_id: str) -> bool: ...
    def followed_channel_ids(self) -> set[str]: ...
    def follow(self, user_id: str, channel_id: str) -> bool: ...
    def unfollow(self, user_id: str, channel_id: str) -> bool: ...
    def set_status(self, user_id: str, channel_id: str, status: WatchlistStatus) -> bool: ...
    def list_followed(self, user_id: str) -> dict[str, tuple[WatchlistStatus, str]]: ...
    def list_channels(self, channel_ids: set[str]) -> list[WatchlistChannelDto]: ...
    def list_to_collect(self, user_id: str | None = None) -> list[WatchlistChannelDto]: ...


class SqliteWatchlistRepository:
    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager
        self._db.run_migrations()

    def get_by_id(self, channel_id: str) -> WatchlistChannelDto | None:
        row = self._db.connection.execute(
            "SELECT * FROM watchlist_channels WHERE id = ?", (channel_id,)
        ).fetchone()
        return self._to_dto(row) if row else None

    def find(
        self, handle: str, telegram_channel_id: int | None = None
    ) -> WatchlistChannelDto | None:
        """By Telegram's own number when known, because a channel can change its handle."""
        row = self._db.connection.execute(
            """
            SELECT * FROM watchlist_channels
            WHERE telegram_channel_id = ? OR LOWER(handle) = LOWER(?)
            ORDER BY telegram_channel_id IS ? DESC
            """,
            (telegram_channel_id, handle.strip(), telegram_channel_id),
        ).fetchone()
        return self._to_dto(row) if row else None

    def create_channel(
        self,
        channel_id: str,
        handle: str,
        title: str,
        language: ChannelLanguage,
        subscribers_count: int = 0,
        telegram_channel_id: int | None = None,
    ) -> WatchlistChannelDto:
        self._db.connection.execute(
            """
            INSERT INTO watchlist_channels (
                id, handle, title, language, added_at, subscribers_count, telegram_channel_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                channel_id,
                handle,
                title,
                language,
                datetime.now(UTC).strftime("%Y-%m-%d"),
                subscribers_count,
                telegram_channel_id,
            ),
        )
        self._db.connection.commit()
        return WatchlistChannelDto(
            id=channel_id,
            handle=handle,
            title=title,
            language=language,
            subscribers_count=subscribers_count,
            telegram_channel_id=telegram_channel_id,
        )

    def update_metadata(
        self, channel_id: str, handle: str, title: str, subscribers_count: int
    ) -> None:
        self._db.connection.execute(
            """
            UPDATE watchlist_channels
            SET handle = ?, title = ?, subscribers_count = COALESCE(NULLIF(?, 0), subscribers_count)
            WHERE id = ?
            """,
            (handle, title, subscribers_count, channel_id),
        )
        self._db.connection.commit()

    def update_last_collection(
        self, channel_id: str, last_collected_at: str, last_error: str | None = None
    ) -> None:
        self._db.connection.execute(
            "UPDATE watchlist_channels SET last_collected_at = ?, last_error = ? WHERE id = ?",
            (last_collected_at, last_error, channel_id),
        )
        self._db.connection.commit()

    def mark_in_directory(self, channel_id: str) -> None:
        self._db.connection.execute(
            "UPDATE watchlist_channels SET in_directory = 1 WHERE id = ?", (channel_id,)
        )
        self._db.connection.commit()

    def is_followed(self, channel_id: str) -> bool:
        return channel_id in self.followed_channel_ids()

    def followed_channel_ids(self) -> set[str]:
        """Channels on the list of at least one account, paused ones included."""
        rows = self._db.connection.execute("SELECT DISTINCT channel_id FROM user_channels")
        return {str(r["channel_id"]) for r in rows}

    def follow(self, user_id: str, channel_id: str) -> bool:
        """False when the account already follows the channel."""
        cursor = self._db.connection.execute(
            """
            INSERT OR IGNORE INTO user_channels (user_id, channel_id, status, added_at)
            VALUES (?, ?, 'active', ?)
            """,
            (user_id, channel_id, datetime.now(UTC).strftime("%Y-%m-%d")),
        )
        self._db.connection.commit()
        return cursor.rowcount > 0

    def unfollow(self, user_id: str, channel_id: str) -> bool:
        cursor = self._db.connection.execute(
            "DELETE FROM user_channels WHERE user_id = ? AND channel_id = ?", (user_id, channel_id)
        )
        self._db.connection.commit()
        return cursor.rowcount > 0

    def set_status(self, user_id: str, channel_id: str, status: WatchlistStatus) -> bool:
        cursor = self._db.connection.execute(
            "UPDATE user_channels SET status = ? WHERE user_id = ? AND channel_id = ?",
            (status, user_id, channel_id),
        )
        self._db.connection.commit()
        return cursor.rowcount > 0

    def list_followed(self, user_id: str) -> dict[str, tuple[WatchlistStatus, str]]:
        """Channel id -> (status, date added), most recently added first."""
        rows = self._db.connection.execute(
            """
            SELECT channel_id, status, added_at FROM user_channels
            WHERE user_id = ? ORDER BY added_at DESC, rowid DESC
            """,
            (user_id,),
        ).fetchall()
        return {
            str(r["channel_id"]): (cast(WatchlistStatus, str(r["status"])), str(r["added_at"]))
            for r in rows
        }

    def list_channels(self, channel_ids: set[str]) -> list[WatchlistChannelDto]:
        rows = self._db.connection.execute("SELECT * FROM watchlist_channels").fetchall()
        return [self._to_dto(r) for r in rows if str(r["id"]) in channel_ids]

    def list_to_collect(self, user_id: str | None = None) -> list[WatchlistChannelDto]:
        """Channels that are active for this account, or for at least one account."""
        rows = self._db.connection.execute(
            """
            SELECT * FROM watchlist_channels w WHERE EXISTS (
                SELECT 1 FROM user_channels u
                WHERE u.channel_id = w.id AND u.status = 'active' AND (? IS NULL OR u.user_id = ?)
            ) ORDER BY w.id
            """,
            (user_id, user_id),
        ).fetchall()
        return [self._to_dto(r) for r in rows]

    @staticmethod
    def _to_dto(row: sqlite3.Row) -> WatchlistChannelDto:
        return WatchlistChannelDto(
            id=str(row["id"]),
            handle=str(row["handle"]),
            title=str(row["title"]),
            language=cast(ChannelLanguage, str(row["language"])),
            subscribers_count=int(row["subscribers_count"]),
            telegram_channel_id=row["telegram_channel_id"],
            last_collected_at=row["last_collected_at"],
            last_error=row["last_error"],
        )
