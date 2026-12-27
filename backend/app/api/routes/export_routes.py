"""Routes for exporting monitored channels and cluster coordination data."""

from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.core.dependencies import CurrentUserDep, ExportServiceDep
from app.dtos.export_dto import ExportFormat, ExportQuotaDto, ExportScope

router = APIRouter(prefix="/api/v1", tags=["export"])


@router.get("/export/quota", response_model=ExportQuotaDto)
def get_export_quota(user: CurrentUserDep, export_service: ExportServiceDep) -> ExportQuotaDto:
    return export_service.get_quota(user_id=user.id)


@router.get("/export/download")
def download_export(
    user: CurrentUserDep,
    export_service: ExportServiceDep,
    scope: Annotated[ExportScope, Query()] = "groups",
    format: Annotated[ExportFormat, Query()] = "csv",
) -> Response:
    receipt, payload = export_service.trigger_export(
        user_id=user.id, scope=scope, export_format=format
    )
    media_type = "text/csv; charset=utf-8" if format == "csv" else "application/json"
    headers = {"Content-Disposition": f'attachment; filename="{receipt.file_name}"'}
    if format == "csv":
        payload = "\ufeff" + payload  # Tells Excel the file is UTF-8, so diacritics and Cyrillic show.
    return Response(content=payload, media_type=media_type, headers=headers)
