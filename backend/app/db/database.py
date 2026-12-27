"""Database connection and deterministic SQL migration manager."""

import importlib.util
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations" / "versions"


def _load_migrations() -> list[ModuleType]:
    modules: list[ModuleType] = []
    for path in sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Unable to load migration module from {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    return modules


class DatabaseManager:
    """Manages connections and schema migrations following Single Responsibility Principle."""

    def __init__(self, sqlite_path: str = ":memory:") -> None:
        self._sqlite_path = sqlite_path
        # Requests run in several threads at once. Sharing one connection between them mixes up
        # their results, so each thread has its own. An in-memory database only has one.
        self._per_thread = threading.local()
        self._shared = self._connect() if sqlite_path == ":memory:" else None
        self._migration_lock = threading.Lock()
        self._migrated_to: str | None = None

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._sqlite_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        if self._sqlite_path != ":memory:":
            conn.execute("PRAGMA busy_timeout = 15000")
            conn.execute("PRAGMA journal_mode = WAL")
        return conn

    @property
    def sqlite_path(self) -> str:
        return self._sqlite_path

    @property
    def connection(self) -> sqlite3.Connection:
        if self._shared is not None:
            return self._shared
        conn: sqlite3.Connection | None = getattr(self._per_thread, "connection", None)
        if conn is None:
            conn = self._per_thread.connection = self._connect()
        return conn

    def run_migrations(self) -> str:
        """Brings the database up to date; every later call returns at once."""
        with self._migration_lock:
            if self._migrated_to is None:
                self._migrated_to = self._migrate()
            return self._migrated_to

    def _migrate(self) -> str:
        migrations = _load_migrations()
        cursor = self.connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                revision TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL
            );
            """
        )
        cursor.execute("SELECT revision FROM schema_migrations")
        applied_revisions = {row[0] for row in cursor.fetchall()}
        latest_revision = "none"

        for index, migration in enumerate(migrations):
            revision_id = str(migration.REVISION_ID)
            if revision_id in applied_revisions:
                latest_revision = revision_id
                continue

            statements: tuple[str, ...] = tuple(migration.UPGRADE_SQL)
            for statement in statements:
                cursor.execute(statement)

            applied_ts = f"2026-11-02T12:00:{index:02d}Z"
            cursor.execute(
                """
                INSERT OR IGNORE INTO schema_migrations (revision, applied_at)
                VALUES (?, ?)
                """,
                (revision_id, applied_ts),
            )
            latest_revision = revision_id

        self.connection.commit()
        return latest_revision

    def get_current_revision(self) -> str:
        self.run_migrations()
        cursor = self.connection.cursor()
        cursor.execute("SELECT revision FROM schema_migrations ORDER BY revision DESC LIMIT 1")
        row = cursor.fetchone()
        return str(row["revision"]) if row else str(datetime.now(UTC))


def _create_default_db_manager() -> DatabaseManager:
    try:
        from app.core.config import get_settings
        settings = get_settings()
        path = settings.sqlite_path if settings.sqlite_path else ":memory:"
    except Exception:
        path = ":memory:"
    if path != ":memory:" and not Path(path).is_absolute():
        backend_dir = Path(__file__).resolve().parents[2]
        path = str((backend_dir / path).resolve())
    mgr = DatabaseManager(sqlite_path=path)
    mgr.run_migrations()
    return mgr


_default_db_manager: DatabaseManager | None = None


def get_database_manager() -> DatabaseManager:
    global _default_db_manager
    if _default_db_manager is None:
        _default_db_manager = _create_default_db_manager()
    return _default_db_manager
