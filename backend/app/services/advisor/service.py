"""Điều phối luồng Tự cấu hình nhanh: tải Sheet/file → thống kê → gọi AI (chỉ TH 1 & TH 2) → trộn kết quả."""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Literal

import httpx
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.schemas.advisor_schema import BlendStrength, ConfigSuggestionResponse, DataTier
from app.services.advisor.ai_advisor import AiPriorMap, generate_ai_prior
from app.services.advisor.blender import build_suggestion, classify_overall_tier
from app.services.advisor.sheet_fetcher import fetch_sheet_csv
from app.services.advisor.sheet_profiler import SheetProfile, profile_table
from app.services.campaign_service import get_form, structure_of
from app.services.excel_reader import read_table
from app.services.gemini_keys import run_with_keys


async def suggest_form_config(
    session: AsyncSession,
    form_id: uuid.UUID,
    *,
    sheet_url: str | None = None,
    file_bytes: bytes | None = None,
    filename: str | None = None,
    target_audience: str | None = None,
    blend_strength: BlendStrength = BlendStrength.SMOOTH,
    keep_min_one_percent: bool = False,
    http_client: httpx.AsyncClient | None = None,
) -> ConfigSuggestionResponse:
    """Phân tích Sheet/Excel (nếu có) và trả về đề xuất cấu hình toàn bộ form."""
    started = time.perf_counter()
    form = await get_form(session, form_id)
    structure = structure_of(form)

    source_kind: Literal["SHEET_URL", "FILE", "AI_ONLY"] = "AI_ONLY"
    frame: pd.DataFrame = pd.DataFrame()

    if file_bytes is not None:
        source_kind = "FILE"
        frame = await asyncio.to_thread(read_table, file_bytes, filename or "sheet.xlsx", allow_empty=True)
    elif sheet_url and sheet_url.strip():
        source_kind = "SHEET_URL"
        raw_bytes, fetched_name = await fetch_sheet_csv(sheet_url, client=http_client)
        frame = await asyncio.to_thread(read_table, raw_bytes, fetched_name, allow_empty=True)

    profile: SheetProfile = await asyncio.to_thread(profile_table, frame, structure)
    tier = classify_overall_tier(profile.valid_rows)

    # Quy tắc đã chốt (SPEC-025): TH 3 chạy thuần trên máy (<1s, 0 lượt AI); chỉ gọi Gemini ở TH 1 & TH 2.
    ai_prior: AiPriorMap | None = None
    if tier != DataTier.SUFFICIENT:
        model = get_settings().GEMINI_MODEL
        ai_prior = await run_with_keys(
            lambda client: generate_ai_prior(client, structure, model, target_audience=target_audience)
        )

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return await asyncio.to_thread(
        build_suggestion,
        structure,
        profile,
        source_kind=source_kind,
        ai_prior=ai_prior,
        blend_strength=blend_strength,
        keep_min_one_percent=keep_min_one_percent,
        elapsed_ms=elapsed_ms,
    )
