"""Logins and registrations that wait for the code sent by email, backed by SQLite."""

import time
from dataclasses import dataclass
from typing import Protocol

from app.db.database import DatabaseManager

# Kept a little after they expire, because they count towards the limit of emails per address.
KEEP_SECONDS = 60 * 60


@dataclass(frozen=True)
class PendingCode:
    """`user_id` is set for a login; `username` and `password_hash` for a new account."""

    id: str
    user_id: str | None
    email: str
    username: str | None
    password_hash: str | None
    code_hash: str
    attempts: int
    sends: int
    last_sent_at: int
    expires_at: int


class IEmailCodeRepository(Protocol):
    def add(self, pending: PendingCode) -> None: ...
    def get(self, code_id: str) -> PendingCode | None: ...
    def count_attempt(self, code_id: str, max_attempts: int) -> bool: ...
    def replace_code(
        self, code_id: str, code_hash: str, expires_at: int, sent_before: int
    ) -> bool: ...
    def use(self, code_id: str, code_hash: str) -> bool: ...
    def delete(self, code_id: str) -> None: ...
    def emails_sent_since(self, email: str, since: int) -> int: ...


class SqliteEmailCodeRepository:
    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager
        self._db.run_migrations()

    def _write(self, sql: str, values: tuple[object, ...]) -> int:
        cursor = self._db.connection.execute(sql, values)
        self._db.connection.commit()
        return cursor.rowcount

    def add(self, pending: PendingCode) -> None:
        self._write(
            "DELETE FROM email_codes WHERE last_sent_at < ?", (int(time.time()) - KEEP_SECONDS,)
        )
        self._write(
            "INSERT INTO email_codes (id, user_id, email, username, password_hash, code_hash, "
            "attempts, sends, last_sent_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                pending.id,
                pending.user_id,
                pending.email,
                pending.username,
                pending.password_hash,
                pending.code_hash,
                pending.attempts,
                pending.sends,
                pending.last_sent_at,
                pending.expires_at,
            ),
        )

    def get(self, code_id: str) -> PendingCode | None:
        row = self._db.connection.execute(
            "SELECT * FROM email_codes WHERE id = ?", (code_id,)
        ).fetchone()
        return PendingCode(**dict(row)) if row else None

    def count_attempt(self, code_id: str, max_attempts: int) -> bool:
        """Counts a try before the code is checked, so parallel guesses can't get extra ones."""
        return (
            self._write(
                "UPDATE email_codes SET attempts = attempts + 1 "
                "WHERE id = ? AND attempts < ? AND expires_at > ?",
                (code_id, max_attempts, int(time.time())),
            )
            == 1
        )

    def replace_code(
        self, code_id: str, code_hash: str, expires_at: int, sent_before: int
    ) -> bool:
        """Swaps in a new code; False when one was already sent after `sent_before`."""
        return (
            self._write(
                "UPDATE email_codes SET code_hash = ?, expires_at = ?, sends = sends + 1, "
                "last_sent_at = ? WHERE id = ? AND last_sent_at <= ?",
                (code_hash, expires_at, int(time.time()), code_id, sent_before),
            )
            == 1
        )

    def use(self, code_id: str, code_hash: str) -> bool:
        """Removes the code, so it works once. False when another request was faster."""
        return (
            self._write(
                "DELETE FROM email_codes WHERE id = ? AND code_hash = ?", (code_id, code_hash)
            )
            == 1
        )

    def delete(self, code_id: str) -> None:
        self._write("DELETE FROM email_codes WHERE id = ?", (code_id,))

    def emails_sent_since(self, email: str, since: int) -> int:
        row = self._db.connection.execute(
            "SELECT COALESCE(SUM(sends), 0) FROM email_codes WHERE email = ? AND last_sent_at > ?",
            (email, since),
        ).fetchone()
        return int(row[0])
