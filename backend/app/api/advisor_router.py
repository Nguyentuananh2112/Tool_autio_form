"""API Tự cấu hình nhanh từ Google Sheet / file Excel / AI (SPEC-025)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from app.api.deps import DbSession
from app.schemas.advisor_schema import BlendStrength, ConfigSuggestionResponse
from app.services.advisor.service import suggest_form_config
from app.services.excel_reader import MAX_FILE_BYTES, ExcelReadError

router = APIRouter(prefix="/forms/{form_id}", tags=["advisor"])


@router.post("/suggest-config", response_model=ConfigSuggestionResponse)
async def suggest_config(
    form_id: uuid.UUID,
    session: DbSession,
    sheet_url: Annotated[str | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
    target_audience: Annotated[str | None, Form()] = None,
    blend_strength: Annotated[BlendStrength, Form()] = BlendStrength.SMOOTH,
    keep_min_one_percent: Annotated[bool, Form()] = False,
) -> ConfigSuggestionResponse:
    """Phân tích Sheet / file / AI để gợi ý thông số cho toàn bộ form (TH 1, TH 2, TH 3)."""
    file_bytes: bytes | None = None
    filename: str | None = None
    if file is not None and file.filename:
        content = await file.read(MAX_FILE_BYTES + 1)
        if len(content) > MAX_FILE_BYTES:
            raise ExcelReadError("File quá lớn (tối đa 20 MB).")
        file_bytes = content
        filename = file.filename

    return await suggest_form_config(
        session,
        form_id,
        sheet_url=sheet_url,
        file_bytes=file_bytes,
        filename=filename,
        target_audience=target_audience,
        blend_strength=blend_strength,
        keep_min_one_percent=keep_min_one_percent,
    )
