import threading
from pathlib import Path

from app.db.database import DatabaseManager


def test_threads_reading_at_the_same_time_get_their_own_results(tmp_path: Path) -> None:
    db = DatabaseManager(str(tmp_path / "test.db"))
    db.run_migrations()
    query = "SELECT revision FROM schema_migrations"
    expected = len(db.connection.execute(query).fetchall())
    wrong: list[object] = []

    def read() -> None:
        try:
            for _ in range(300):
                rows = len(db.connection.execute(query).fetchall())
                if rows != expected:
                    wrong.append(rows)
        except Exception as exc:
            wrong.append(exc)

    threads = [threading.Thread(target=read) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert expected > 0
    assert wrong == []
