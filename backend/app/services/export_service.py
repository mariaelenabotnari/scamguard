"""Export quota enforcement and data extraction service for channels and clusters."""

import csv
import io
import json
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from app.core.errors import AppError
from app.db.database import DatabaseManager
from app.dtos.export_dto import (
    ExportFormat,
    ExportQuotaDto,
    ExportReceiptDto,
    ExportScope,
)
from app.services.group_service import GroupService
from app.services.watchlist_service import WatchlistService

DAILY_EXPORTS_LIMIT = 50
MAX_ROWS_PER_EXPORT = 5000


def _csv(header: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(header)
    writer.writerows([_safe_cell(value) for value in row] for row in rows)
    return output.getvalue()


def _safe_cell(value: object) -> object:
    """Post text comes from strangers: stop Excel from running a cell that starts like a formula."""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


class ExportService:
    """Enforces daily export rate limits and generates CSV/JSON data payloads."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        watchlist: WatchlistService,
        groups: GroupService,
    ) -> None:
        self._db = db_manager
        self._watchlist = watchlist
        self._groups = groups

    def get_quota(self, user_id: str) -> ExportQuotaDto:
        today_prefix = datetime.now(UTC).strftime("%Y-%m-%d")
        conn = self._db.connection
        row = conn.execute(
            """
            SELECT COUNT(*) AS used_today
            FROM export_usage
            WHERE actor_key = ? AND exported_at LIKE ?
            """,
            (user_id, f"{today_prefix}%"),
        ).fetchone()

        used_today = int(row["used_today"]) if row is not None else 0

        return ExportQuotaDto(
            maxRowsPerExport=MAX_ROWS_PER_EXPORT,
            dailyExportsLimit=DAILY_EXPORTS_LIMIT,
            dailyExportsUsed=used_today,
        )

    def trigger_export(
        self,
        user_id: str,
        scope: ExportScope,
        export_format: ExportFormat,
    ) -> tuple[ExportReceiptDto, str]:
        quota = self.get_quota(user_id=user_id)
        if quota.daily_exports_used >= quota.daily_exports_limit:
            raise AppError(
                code="EXPORT_QUOTA_EXCEEDED",
                message=f"You have used all {quota.daily_exports_limit} exports for today.",
                status_code=429,
                details={
                    "daily_limit": quota.daily_exports_limit,
                    "daily_used": quota.daily_exports_used,
                },
            )

        now = datetime.now(UTC)
        date_str = now.strftime("%Y-%m-%d")
        timestamp_str = now.strftime("%Y-%m-%d %H:%M:%S")

        limit = quota.max_rows_per_export
        if scope == "channels":
            channels = self._watchlist.list_channels(user_id)[:limit]
            rows_count = len(channels)
            records = [c.model_dump(by_alias=True) for c in channels]
            table = _csv(
                ["handle", "title", "language", "status", "risk_score", "risk_level", "posts"]
                + ["shared_messages", "possible_narratives", "main_narrative", "explanation"],
                [
                    [c.handle.lstrip("@"), c.title, c.language, c.status, c.risk.score, c.risk.band]
                    + [c.risk.posts_count, c.risk.shared_groups_count]
                    + [c.risk.flagged_groups_count, c.risk.main_narrative or "", c.risk.summary]
                    for c in channels
                ],
            )
        else:
            groups = self._groups.list_groups(user_id)[:limit]
            rows_count = len(groups)
            records = [g.model_dump(by_alias=True) for g in groups]
            table = _csv(
                ["id", "first_posted_at", "last_posted_at", "channels", "posts", "match"]
                + ["similarity", "label", "narrative", "label_score", "text"],
                [
                    [g.id, g.first_posted_at, g.last_posted_at]
                    + [" ".join(c.handle.lstrip("@") for c in g.channels), g.posts_count, g.match_kind]
                    + [g.average_similarity, g.label.status, g.label.narrative or ""]
                    + [g.label.score if g.label.score is not None else "", g.text]
                    for g in groups
                ],
            )
        payload = (
            json.dumps(records, indent=2, ensure_ascii=False) if export_format == "json" else table
        )

        # Log usage
        conn = self._db.connection
        conn.execute(
            """
            INSERT INTO export_usage (
                id, actor_key, account_tier, scope, format,
                rows_exported, exported_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                user_id,
                "account",
                scope,
                export_format,
                rows_count,
                now.isoformat(),
            ),
        )
        conn.commit()

        receipt = ExportReceiptDto(
            fileName=f"scamguard_{scope}_{date_str}.{export_format}",
            format=export_format,
            scope=scope,
            rowsExported=rows_count,
            generatedAt=timestamp_str,
        )
        return receipt, payload
