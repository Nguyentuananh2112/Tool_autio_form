"""Gọi Gemini 1 lần cho cả form để sinh tỷ lệ tiên nghiệm (AI Prior) cho TH 1 & TH 2 (SPEC-025)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.schemas.advisor_schema import QuestionKind
from app.schemas.form_schema import OTHER_OPTION_VALUE, ParsedFormStructure, ParsedQuestion
from app.services.answer_coercion import normalize
from app.services.gemini_call import GeminiCallError, generate_json
from app.services.logic.ai_reader import describe_form


class AiOptionWeight(BaseModel):
    value: str
    weight: float = Field(ge=0.0, le=100.0)


class AiQuestionPriorItem(BaseModel):
    entry_id: str
    kind: str = "CATEGORICAL"
    weights: list[AiOptionWeight] = Field(default_factory=list)
    min_checked: int | None = None
    max_checked: int | None = None
    is_sensitive: bool = False
    sensitive_reason: str = ""


class AiGridPriorItem(BaseModel):
    # entry_id của hàng đầu tiên trong khối lưới (tránh sai lệch do tiêu đề lưới dài/trùng)
    first_entry_id: str
    mean: float = Field(ge=0.0, le=100.0)


class AiAdvisorPayload(BaseModel):
    questions: list[AiQuestionPriorItem] = Field(default_factory=list)
    grid_means: list[AiGridPriorItem] = Field(default_factory=list)


@dataclass(slots=True)
class CleanQuestionPrior:
    kind: QuestionKind
    # Trắc nghiệm: xác suất tổng = 1.0 theo value; Checkbox: xác suất 0..1 cho từng ô
    probs: dict[str, float] = field(default_factory=dict)
    min_checked: int | None = None
    max_checked: int | None = None
    is_sensitive: bool = False
    sensitive_reason: str | None = None


@dataclass(slots=True)
class AiPriorMap:
    questions: dict[str, CleanQuestionPrior] = field(default_factory=dict)
    # grid_item_id -> mean mục tiêu
    grid_means: dict[int, float] = field(default_factory=dict)
    model: str | None = None


ADVISOR_INSTRUCTIONS = """Bạn là chuyên gia nghiên cứu thị trường & thiết kế bảng hỏi tại Việt Nam.
Đọc TOÀN BỘ form dưới đây và đề xuất phân phối tỷ lệ trả lời THỰC TẾ, TỰ NHIÊN cho người trả lời tại Việt Nam
(KHÔNG chia đều máy móc như Nam 34% / Nữ 33% / Khác 33%).

Quy tắc cho từng phần:
1) questions — xét mọi câu có lựa chọn (trắc nghiệm, thả xuống, thang đo, hàng lưới, hộp kiểm):
   - entry_id: chỉ phần chữ số.
   - kind: "ORDINAL" nếu câu có thứ bậc tự nhiên (thang 1–5/1–10, Likert đồng ý/hài lòng/mức độ, khoảng tuổi, thu nhập, thời gian);
     "CATEGORICAL" nếu câu danh mục không có thứ bậc (giới tính, nghề nghiệp, nơi ở, tên người, tên thương hiệu);
     "MULTI_SELECT" cho câu hộp kiểm.
   - weights: danh sách {value, weight} trong đó value CHÉP NGUYÊN VĂN từ lựa chọn (giữ dấu tiếng Việt).
     * Câu một lựa chọn: weight là % từ 0..100, tổng xấp xỉ 100. Ví dụ Giới tính: "Khác" chỉ ~1–2%; độ tuổi/nghề nghiệp hợp với chủ đề khảo sát;
       thang đánh giá tự nhiên (thường nghiêng nhẹ tích cực 3.5–4.2/5 thay vì đều tăm tắp).
     * Câu hộp kiểm (chọn nhiều): weight là xác suất ĐỘC LẬP 0..100 của từng ô (mạng xã hội phổ biến 60–80%, ô ít phổ biến 10–25%, ô "Không có…" 3–10%).
     * Ô "Mục khác" dùng value "__other_option__" với weight nhỏ (0–5%) hoặc 0 nếu ít người tự gõ.
   - min_checked, max_checked: chỉ điền cho hộp kiểm nếu tiêu đề hoặc ngữ cảnh có giới hạn (VD "tối đa 3" → max_checked=3).
   - is_sensitive: true NẾU là câu theo dõi nguồn phát form / định danh cá nhân mà người chạy form phải tự chọn
     (VD "Bạn nhận form khảo sát này từ ai?", "Cộng tác viên giới thiệu", "Mã sinh viên", "Lớp / Nhóm").
     Điền sensitive_reason ngắn gọn bằng tiếng Việt.
2) grid_means — với mỗi khối câu lưới (nhiều hàng có chung tiêu đề lưới), trả về {first_entry_id, mean} là điểm trung bình
   hợp lý trên thang đo của lưới đó (VD thang 1–5 thường 3.6–4.2).

Không cần đưa câu tự luận hay ngày/giờ vào questions (trừ câu tự luận định danh như Họ tên/MSSV nếu muốn gắn is_sensitive).
"""


def build_advisor_prompt(structure: ParsedFormStructure, target_audience: str | None = None) -> str:
    audience = (target_audience or "").strip()[:400]
    audience_block = f'\nĐối tượng khảo sát mục tiêu do người dùng mô tả: "{audience}".\n' if audience else ""
    return f"{ADVISOR_INSTRUCTIONS}{audience_block}\nFORM:\n{describe_form(structure)}"


def _entry(raw: str) -> str:
    return raw.strip().removeprefix("entry.").removeprefix("entry ").strip()


def _match_option_value(question: ParsedQuestion, raw: str) -> str | None:
    if raw.strip() == OTHER_OPTION_VALUE and question.has_other:
        return OTHER_OPTION_VALUE
    for opt in question.options:
        if raw == opt.value:
            return opt.value
    wanted = normalize(raw)
    for opt in question.options:
        if wanted in (normalize(opt.value), normalize(opt.label)):
            return opt.value
    loose = normalize(raw, strip_accents=True)
    for opt in question.options:
        if loose == normalize(opt.label, strip_accents=True):
            return opt.value
    return None


def _parse_kind(raw: str, question: ParsedQuestion) -> QuestionKind:
    if question.is_text:
        return QuestionKind.TEXT
    if question.is_multi_select:
        return QuestionKind.MULTI_SELECT
    upper = (raw or "").strip().upper()
    if upper == "ORDINAL":
        return QuestionKind.ORDINAL
    return QuestionKind.CATEGORICAL


def sanitize_ai_prior(payload: AiAdvisorPayload, structure: ParsedFormStructure, model: str | None) -> AiPriorMap:
    questions_by_id = {q.entry_id: q for q in structure.questions}
    clean_questions: dict[str, CleanQuestionPrior] = {}

    for item in payload.questions:
        entry = _entry(item.entry_id)
        question = questions_by_id.get(entry)
        if question is None:
            continue
        raw_map: dict[str, float] = {}
        for ow in item.weights:
            matched = _match_option_value(question, ow.value)
            if matched is not None:
                raw_map[matched] = max(0.0, min(100.0, float(ow.weight)))

        probs: dict[str, float] = {}
        if question.is_multi_select:
            for opt in question.options:
                default_p = 0.0 if opt.is_other else 0.3
                probs[opt.value] = raw_map[opt.value] / 100.0 if opt.value in raw_map else default_p
        elif question.options:
            total = sum(raw_map.get(opt.value, 0.0) for opt in question.options)
            if total > 0:
                probs = {opt.value: raw_map.get(opt.value, 0.0) / total for opt in question.options}

        clean_questions[entry] = CleanQuestionPrior(
            kind=_parse_kind(item.kind, question),
            probs=probs,
            min_checked=item.min_checked if item.min_checked is not None and item.min_checked >= 0 else None,
            max_checked=item.max_checked if item.max_checked is not None and item.max_checked >= 1 else None,
            is_sensitive=bool(item.is_sensitive),
            sensitive_reason=item.sensitive_reason.strip()[:240] or None,
        )

    grid_means: dict[int, float] = {}
    for gm in payload.grid_means:
        q = questions_by_id.get(_entry(gm.first_entry_id))
        if q is not None and q.grid_item_id is not None:
            grid_means[q.grid_item_id] = float(gm.mean)

    return AiPriorMap(questions=clean_questions, grid_means=grid_means, model=model)


def _parse_response(response: Any) -> AiAdvisorPayload:
    parsed = getattr(response, "parsed", None)
    try:
        if isinstance(parsed, AiAdvisorPayload):
            return parsed
        if isinstance(parsed, dict):
            return AiAdvisorPayload.model_validate(parsed)
        text = getattr(response, "text", None)
        if text:
            return AiAdvisorPayload.model_validate(json.loads(text))
    except (ValidationError, json.JSONDecodeError) as exc:
        raise GeminiCallError(f"Gemini trả về gợi ý cấu hình không đúng định dạng: {exc}") from exc
    raise GeminiCallError("Gemini không trả về gợi ý cấu hình.")


async def generate_ai_prior(
    client: Any, structure: ParsedFormStructure, model: str, *, target_audience: str | None = None
) -> AiPriorMap:
    """Một lần gọi Gemini cho cả form để tạo AI Prior."""
    prompt = build_advisor_prompt(structure, target_audience)
    response = await generate_json(client, model, prompt, AiAdvisorPayload, temperature=0.25)
    used_model = getattr(response, "model_version", None) or model
    return sanitize_ai_prior(_parse_response(response), structure, used_model if isinstance(used_model, str) else model)
