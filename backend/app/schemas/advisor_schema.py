"""DTO cho tính năng Tự cấu hình nhanh từ Google Sheet / Excel / AI (SPEC-025)."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.campaign_schema import QuestionRuleConfig


class DataTier(StrEnum):
    EMPTY = "EMPTY"          # TH 1: n = 0 (Sheet trống hoặc không có Sheet → 100% AI)
    SMALL = "SMALL"          # TH 2: ít dữ liệu (1..49 dòng hoặc nhánh < ngưỡng → Sheet + AI làm mượt)
    SUFFICIENT = "SUFFICIENT"  # TH 3: đủ dữ liệu (≥ 50 dòng → chạy thuần trên máy, 0 lượt AI)


class BlendStrength(StrEnum):
    SMOOTH = "SMOOTH"        # Làm mượt mạnh (khuyên dùng cho TH 2)
    BALANCED = "BALANCED"    # Cân bằng Sheet + AI
    STRICT = "STRICT"        # Bám sát Sheet


class QuestionKind(StrEnum):
    ORDINAL = "ORDINAL"          # Thang đo / có thứ tự (Likert, mức độ, khoảng tuổi…)
    CATEGORICAL = "CATEGORICAL"  # Danh mục không thứ tự (Giới tính, nghề nghiệp, tên…)
    MULTI_SELECT = "MULTI_SELECT"
    TEXT = "TEXT"
    DATE_TIME = "DATE_TIME"


class QuestionSourceBadge(StrEnum):
    SHEET = "SHEET"
    BLENDED = "BLENDED"
    AI = "AI"
    MANUAL = "MANUAL"


class QuestionSuggestion(BaseModel):
    entry_id: str
    title: str
    page_index: int
    question_type: int
    tier: DataTier
    source: QuestionSourceBadge
    kind: QuestionKind
    n_effective: int = 0
    matched_column: str | None = None
    rule: QuestionRuleConfig
    # Tỷ lệ thô từ Sheet (để so sánh trước/sau làm mượt ở TH 2)
    raw_weights: dict[str, float] = Field(default_factory=dict)
    # Tỷ lệ ứng với 3 mức làm mượt → đổi mức trên UI tức thì, không gọi lại AI
    weights_by_blend: dict[str, dict[str, float]] = Field(default_factory=dict)
    # Tỷ lệ khi bật "Giữ tối thiểu 1% cho đáp án chưa ai chọn" (TH 3)
    weights_with_floor: dict[str, float] = Field(default_factory=dict)
    requires_manual_choice: bool = False
    manual_reason: str | None = None
    # Câu mẫu đã lọc PII dùng làm bối cảnh/văn phong cho Gemini (không đưa thẳng vào text_pool)
    reference_examples: list[str] = Field(default_factory=list)
    other_samples: list[str] = Field(default_factory=list)


class SpssGroupSuggestion(BaseModel):
    group_id: str
    name: str
    entries: list[str]
    n_effective: int = 0
    mean: float
    std: float
    r: float | None = None
    alpha_target: float
    observed_mean: float | None = None
    observed_std: float | None = None
    observed_alpha: float | None = None
    warning: str | None = None
    recommended_checked: bool = True


class BranchShare(BaseModel):
    label: str
    percent: float
    target_title: str | None = None


class BranchSummary(BaseModel):
    entry_id: str
    title: str
    shares: list[BranchShare] = Field(default_factory=list)


class SheetQualityReport(BaseModel):
    source_kind: Literal["SHEET_URL", "FILE", "AI_ONLY"]
    total_rows: int = 0
    valid_rows: int = 0
    invalid_rows: int = 0
    straight_liner_rows: int = 0
    matched_questions: int = 0
    total_questions: int = 0
    zero_option_count: int = 0
    warnings: list[str] = Field(default_factory=list)


class ConfigSuggestionResponse(BaseModel):
    tier: DataTier
    used_ai: bool
    model: str | None = None
    elapsed_ms: int = 0
    quality: SheetQualityReport
    questions: list[QuestionSuggestion] = Field(default_factory=list)
    spss_groups: list[SpssGroupSuggestion] = Field(default_factory=list)
    branches: list[BranchSummary] = Field(default_factory=list)
    sensitive_entries: list[str] = Field(default_factory=list)
    text_with_examples: int = 0
