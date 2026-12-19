"""DTO cho API AI, cài đặt và lỗi chung."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.services.gemini_service import DEFAULT_PERSONA, MAX_POOL_SIZE


class GeneratePoolRequest(BaseModel):
    question_title: str = Field(min_length=1, max_length=2000)
    survey_context: str = Field(default="", max_length=2000)
    count: int = Field(default=50, ge=1, le=MAX_POOL_SIZE)
    persona: str = Field(default=DEFAULT_PERSONA, max_length=500)
    # Ví dụ câu trả lời thật trích từ Sheet (đã lọc PII) để AI học văn phong/bối cảnh nhưng cấm chép lại
    reference_examples: list[str] = Field(default_factory=list, max_length=25)


class GeneratePoolResponse(BaseModel):
    answers: list[str]


class AppSettingsRead(BaseModel):
    app_version: str
    data_dir: str
    gemini_model: str
    gemini_key_configured: bool  # có ít nhất một key dùng được (riêng hoặc chung)
    gemini_user_key: bool  # người dùng đã dán key riêng (kho bảo mật Windows)
    gemini_shared_key: bool  # bản cài có key chung nhúng lúc build (khi phát triển: GEMINI_API_KEY)


class GeminiKeyUpdate(BaseModel):
    api_key: str = Field(min_length=10, max_length=255)


class HealthRead(BaseModel):
    status: str
    app_version: str
    database_ok: bool


class ErrorBody(BaseModel):
    """Thân lỗi thống nhất: `message` cho người dùng, `errors` chi tiết (nếu có)."""

    message: str
    errors: list[str] = Field(default_factory=list)
