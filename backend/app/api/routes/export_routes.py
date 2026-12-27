"""Routes for exporting monitored channels and cluster coordination data."""

from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.core.dependencies import CurrentUserDep, ExportServiceDep
from app.dtos.export_dto import (
    ExportFormat,
    ExportQuotaDto,
    ExportReceiptDto,
    ExportScope,
    TriggerExportInputDto,
)

router = APIRouter(prefix="/api/v1", tags=["export"])


@router.get("/export/quota", response_model=ExportQuotaDto)
def get_export_quota(user: CurrentUserDep, export_service: ExportServiceDep) -> ExportQuotaDto:
    return export_service.get_quota(user_id=user.id)


@router.post("/export", response_model=ExportReceiptDto)
def trigger_export(
    input_dto: TriggerExportInputDto, user: CurrentUserDep, export_service: ExportServiceDep
) -> ExportReceiptDto:
    receipt, _ = export_service.trigger_export(
        user_id=user.id, scope=input_dto.scope, export_format=input_dto.format
    )
    return receipt


@router.get("/export/download")
def download_export(
    user: CurrentUserDep,
    export_service: ExportServiceDep,
    scope: Annotated[ExportScope, Query()] = "clusters",
    format: Annotated[ExportFormat, Query()] = "csv",
) -> Response:
    receipt, payload = export_service.trigger_export(
        user_id=user.id, scope=scope, export_format=format
    )
    media_type = "text/csv" if format == "csv" else "application/json"
    headers = {"Content-Disposition": f'attachment; filename="{receipt.file_name}"'}
    return Response(content=payload, media_type=media_type, headers=headers)
