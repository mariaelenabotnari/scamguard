"""Numbers shown around every page."""

from typing import Protocol

from app.db.database import DatabaseManager
from app.dtos.dashboard_dto import ShellSummaryDto


class IDashboardService(Protocol):
    def get_shell_summary(self) -> ShellSummaryDto: ...


class DashboardService(IDashboardService):
    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    def get_shell_summary(self) -> ShellSummaryDto:
        row = self._db.connection.execute(
            "SELECT COUNT(*) AS cnt FROM alerts WHERE LOWER(status) = 'new'"
        ).fetchone()
        return ShellSummaryDto(unreadAlertsCount=int(row["cnt"]))
