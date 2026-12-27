"""DTO for the numbers shown around every page."""

from pydantic import BaseModel, ConfigDict, Field


class ShellSummaryDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    unread_alerts_count: int = Field(..., alias="unreadAlertsCount")
