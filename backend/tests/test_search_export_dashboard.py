"""Tests for unified search, export quotas, and dashboard observability."""

from pathlib import Path

import pytest

from app.core.errors import AppError
from app.db.database import DatabaseManager
from app.repositories.cluster_repository import SqliteClusterRepository
from app.repositories.message_repository import SqliteMessageRepository
from app.repositories.user_repository import SqliteParameterRepository
from app.services.clustering_service import ClusteringService
from app.services.export_service import ExportService
from app.services.scoring_service import ScoringService
from app.services.search_service import SearchService
from app.services.similarity_service import SimilarityService


@pytest.fixture()
def isolated_db(tmp_path: Path) -> DatabaseManager:
    db_file = tmp_path / "test_search_export.db"
    db = DatabaseManager(sqlite_path=str(db_file))
    db.run_migrations()
    return db


def test_search_service_attaches_complete_score_explanations(
    isolated_db: DatabaseManager,
) -> None:
    scoring_service = ScoringService(db_manager=isolated_db)
    msg_repo = SqliteMessageRepository(db_manager=isolated_db)
    cl_repo = SqliteClusterRepository(db_manager=isolated_db)
    param_repo = SqliteParameterRepository(db_manager=isolated_db)
    sim_service = SimilarityService()
    clustering_service = ClusteringService(
        message_repo=msg_repo,
        cluster_repo=cl_repo,
        param_repo=param_repo,
        similarity_service=sim_service,
    )
    search_service = SearchService(
        db_manager=isolated_db,
        scoring_service=scoring_service,
        clustering_service=clustering_service,
    )

    # Clean unseeded database verification
    initial_results = search_service.search_all(query="")
    assert len(initial_results.channels) == 0
    assert len(initial_results.messages) == 0

    # Populate test channels and messages
    conn = isolated_db.connection
    conn.execute(
        """
        INSERT INTO watchlist_channels (id, handle, title, language, subscribers_count, status, added_at, added_by)
        VALUES ('ch-1', '@test1', 'Test 1', 'RO', 1000, 'active', '2026-11-01', 'admin'),
               ('ch-2', '@test2', 'Test 2', 'RO', 2000, 'active', '2026-11-01', 'admin'),
               ('ch-3', '@test3', 'Test 3', 'RU', 3000, 'active', '2026-11-01', 'admin'),
               ('ch-4', '@test4', 'Test 4', 'RO', 4000, 'active', '2026-11-01', 'admin')
        """
    )
    conn.execute(
        """
        INSERT INTO messages (id, channel_id, telegram_message_id, posted_at, view_count, is_deleted_at_source)
        VALUES ('m-1', 'ch-1', 1, '2026-11-02 10:00:00', 100, 0),
               ('m-2', 'ch-2', 2, '2026-11-02 10:05:00', 200, 0),
               ('m-3', 'ch-3', 3, '2026-11-02 10:10:00', 300, 0)
        """
    )
    conn.execute(
        """
        INSERT INTO message_texts (message_id, raw_text)
        VALUES ('m-1', 'Tarifele la gaze cresc vertiginos.'),
               ('m-2', 'Tarifele la gaze si energie electrica.'),
               ('m-3', 'Tarifele la energie electrica.')
        """
    )
    conn.execute(
        """
        INSERT INTO message_norm (message_id, normalised_text, transliterated_text, text_hash)
        VALUES ('m-1', 'tarifele la gaze cresc vertiginos', 'tarifele la gaze cresc vertiginos', 'h1'),
               ('m-2', 'tarifele la gaze si energie electrica', 'tarifele la gaze si energie electrica', 'h2'),
               ('m-3', 'tarifele la energie electrica', 'tarifele la energie electrica', 'h3')
        """
    )
    conn.commit()
    scoring_service.recalculate_all_scores()

    results = search_service.search_all(query="")
    assert len(results.channels) >= 4
    assert len(results.messages) >= 3

    for msg in results.messages:
        assert msg.explanation.parameter_version
        assert msg.explanation.summary
        assert msg.explanation.breakdown.dominant_factor
        assert 0 <= msg.channel_score <= 100
        assert msg.risk_band in ("low", "medium", "high")

    filtered = search_service.search_all(query="gaze")
    assert any("gaze" in m.snippet.lower() for m in filtered.messages)


def test_export_service_rate_limiting_and_format_generation(
    isolated_db: DatabaseManager,
) -> None:
    scoring_service = ScoringService(db_manager=isolated_db)
    msg_repo = SqliteMessageRepository(db_manager=isolated_db)
    cl_repo = SqliteClusterRepository(db_manager=isolated_db)
    param_repo = SqliteParameterRepository(db_manager=isolated_db)
    sim_service = SimilarityService()
    clustering_service = ClusteringService(
        message_repo=msg_repo,
        cluster_repo=cl_repo,
        param_repo=param_repo,
        similarity_service=sim_service,
    )
    export_service = ExportService(
        db_manager=isolated_db,
        scoring_service=scoring_service,
        clustering_service=clustering_service,
    )

    quota = export_service.get_quota(user_id="u1")
    assert (quota.daily_exports_limit, quota.daily_exports_used) == (50, 0)

    receipt_csv, payload_csv = export_service.trigger_export("u1", "channels", "csv")
    assert receipt_csv.format == "csv"
    assert "handle" in payload_csv and "score" in payload_csv
    _, payload_json = export_service.trigger_export("u1", "clusters", "json")
    assert payload_json.startswith("[")

    for _ in range(48):
        export_service.trigger_export("u1", "channels", "csv")
    with pytest.raises(AppError) as exc_info:
        export_service.trigger_export("u1", "channels", "csv")
    assert exc_info.value.code == "EXPORT_QUOTA_EXCEEDED"
    assert exc_info.value.status_code == 429
    # One account's exports don't use up another's.
    assert export_service.get_quota(user_id="u2").daily_exports_used == 0
