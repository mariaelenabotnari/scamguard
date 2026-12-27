"""User, login-session and system parameter repositories backed by SQLite."""

import os
import sqlite3
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from app.core.security import PasswordHasher
from app.db.database import DatabaseManager
from app.dtos.auth_dto import SystemParametersDto


@dataclass(frozen=True)
class StoredUserRecord:
    id: str
    email: str
    username: str
    password_hash: str
    created_at: str


@dataclass(frozen=True)
class StoredSessionRecord:
    id: str
    user_id: str
    refresh_jti: str
    previous_refresh_jti: str | None
    rotated_at: int
    expires_at: int
    revoked: bool


class IUserRepository(Protocol):
    def get_by_email(self, email: str) -> StoredUserRecord | None: ...
    def get_by_username(self, username: str) -> StoredUserRecord | None: ...
    def get_by_id(self, user_id: str) -> StoredUserRecord | None: ...
    def create_user(
        self, user_id: str, email: str, username: str, password_hash: str
    ) -> StoredUserRecord | None: ...
    def update_password_hash(self, user_id: str, password_hash: str) -> None: ...
    def create_session(
        self, session_id: str, user_id: str, refresh_jti: str, expires_at: int
    ) -> None: ...
    def get_session(self, session_id: str) -> StoredSessionRecord | None: ...
    def rotate_session(
        self, session_id: str, old_jti: str, new_jti: str, expires_at: int
    ) -> bool: ...
    def revoke_session(self, session_id: str) -> None: ...


class SqliteUserRepository:
    """Persists accounts in `users` and logins in `auth_sessions`.

    Demo accounts with known passwords are only created when SCAMGUARD_SEED_DEMO_USERS is set
    (the test suite does this); a real deployment starts with no accounts.
    """

    def __init__(self, db_manager: DatabaseManager, hasher: PasswordHasher) -> None:
        self._db = db_manager
        self._db.run_migrations()
        if os.getenv("SCAMGUARD_SEED_DEMO_USERS", "").strip().lower() in ("1", "true", "yes"):
            self._seed_defaults(hasher)

    def _seed_defaults(self, hasher: PasswordHasher) -> None:
        if self._db.connection.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return
        self.create_user(
            "usr-elena-01",
            "elena.botnari@scamguard.md",
            "elena_botnari",
            hasher.hash_password("scamguard2026"),
        )
        self.create_user(
            "usr-ion-02",
            "ion.rusu@scamguard.md",
            "ion_rusu",
            hasher.hash_password("journalist2026"),
        )

    def _find(self, condition: str, value: str) -> StoredUserRecord | None:
        row = self._db.connection.execute(
            f"SELECT id, email, username, password_hash, created_at FROM users WHERE {condition}",
            (value,),
        ).fetchone()
        return StoredUserRecord(**dict(row)) if row else None

    def get_by_email(self, email: str) -> StoredUserRecord | None:
        return self._find("LOWER(email) = LOWER(?)", email.strip())

    def get_by_username(self, username: str) -> StoredUserRecord | None:
        return self._find("LOWER(username) = LOWER(?)", username.strip())

    def get_by_id(self, user_id: str) -> StoredUserRecord | None:
        return self._find("id = ?", user_id)

    def create_user(
        self, user_id: str, email: str, username: str, password_hash: str
    ) -> StoredUserRecord | None:
        """Creates the account, or returns None if the email or username was just taken."""
        record = StoredUserRecord(
            id=user_id,
            email=email,
            username=username,
            password_hash=password_hash,
            created_at=datetime.now(UTC).isoformat(),
        )
        try:
            self._db.connection.execute(
                "INSERT INTO users (id, email, username, password_hash, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, email, username, password_hash, record.created_at),
            )
        except sqlite3.IntegrityError:
            self._db.connection.rollback()
            return None
        self._db.connection.commit()
        return record

    def update_password_hash(self, user_id: str, password_hash: str) -> None:
        self._db.connection.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id)
        )
        self._db.connection.commit()

    def create_session(
        self, session_id: str, user_id: str, refresh_jti: str, expires_at: int
    ) -> None:
        now = int(time.time())
        conn = self._db.connection
        conn.execute("DELETE FROM auth_sessions WHERE expires_at < ?", (now,))
        conn.execute(
            "INSERT INTO auth_sessions (id, user_id, refresh_jti, rotated_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (session_id, user_id, refresh_jti, now, expires_at),
        )
        conn.commit()

    def get_session(self, session_id: str) -> StoredSessionRecord | None:
        row = self._db.connection.execute(
            "SELECT * FROM auth_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if row is None:
            return None
        return StoredSessionRecord(**{**dict(row), "revoked": bool(row["revoked"])})

    def rotate_session(
        self, session_id: str, old_jti: str, new_jti: str, expires_at: int
    ) -> bool:
        """Swaps the refresh token id; False when another request already swapped it."""
        cursor = self._db.connection.execute(
            "UPDATE auth_sessions SET previous_refresh_jti = refresh_jti, refresh_jti = ?, "
            "rotated_at = ?, expires_at = ? WHERE id = ? AND refresh_jti = ? AND revoked = 0",
            (new_jti, int(time.time()), expires_at, session_id, old_jti),
        )
        self._db.connection.commit()
        return cursor.rowcount == 1

    def revoke_session(self, session_id: str) -> None:
        self._db.connection.execute(
            "UPDATE auth_sessions SET revoked = 1 WHERE id = ?", (session_id,)
        )
        self._db.connection.commit()


class IParameterRepository(Protocol):
    def get_latest(self) -> SystemParametersDto: ...
    def create_version(
        self,
        version: str,
        similarity_threshold: float,
        time_window_minutes: int,
        collection_interval_minutes: int,
        min_cluster_channels: int,
        updated_by: str,
    ) -> SystemParametersDto: ...


class SqliteParameterRepository:
    """Persists immutable parameter versions in `parameter_sets`."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager
        self._db.run_migrations()

    def get_latest(self) -> SystemParametersDto:
        cursor = self._db.connection.cursor()
        cursor.execute("SELECT * FROM parameter_sets ORDER BY rowid DESC LIMIT 1")
        row = cursor.fetchone()
        if not row:
            return SystemParametersDto(
                parameterVersion="v1.4",
                similarityThreshold=0.82,
                timeWindowMinutes=30,
                collectionIntervalMinutes=5,
                minClusterChannels=3,
                updatedAt="2026-11-02T12:00:00Z",
                updatedBy="elena.botnari@scamguard.md",
            )
        return SystemParametersDto(
            parameterVersion=str(row["version"]),
            similarityThreshold=float(row["similarity_threshold"]),
            timeWindowMinutes=int(row["time_window_minutes"]),
            collectionIntervalMinutes=int(row["collection_interval_minutes"]),
            minClusterChannels=int(row["min_cluster_channels"]),
            updatedAt=str(row["created_at"]),
            updatedBy=str(row["created_by"]),
        )

    def create_version(
        self,
        version: str,
        similarity_threshold: float,
        time_window_minutes: int,
        collection_interval_minutes: int,
        min_cluster_channels: int,
        updated_by: str,
    ) -> SystemParametersDto:
        now_iso = datetime.now(UTC).isoformat()
        cursor = self._db.connection.cursor()
        cursor.execute(
            """
            INSERT INTO parameter_sets (
                version,
                similarity_threshold,
                time_window_minutes,
                collection_interval_minutes,
                min_cluster_channels,
                created_at,
                created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                version,
                similarity_threshold,
                time_window_minutes,
                collection_interval_minutes,
                min_cluster_channels,
                now_iso,
                updated_by,
            ),
        )
        self._db.connection.commit()
        return SystemParametersDto(
            parameterVersion=version,
            similarityThreshold=similarity_threshold,
            timeWindowMinutes=time_window_minutes,
            collectionIntervalMinutes=collection_interval_minutes,
            minClusterChannels=min_cluster_channels,
            updatedAt=now_iso,
            updatedBy=updated_by,
        )
