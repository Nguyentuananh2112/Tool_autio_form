"""Sinh hàng loạt câu trả lời tự luận bằng Gemini (Batch Pre-generation, Mục 5.3 spec).

Không bao giờ gọi Gemini trong lúc gửi form: pool được sinh trước, lưu vào
`question_rules.cached_ai_pool`, rồi generator bốc từ pool (kèm Micro-Mutation).
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from google import genai
from pydantic import BaseModel, ValidationError

from app.services.gemini_call import PRIMARY_MODEL, GeminiCallError, Sleep, generate_json
from app.services.gemini_keys import run_with_keys
from app.services.humanize.ai_cleanup import clean_ai_text

logger = logging.getLogger(__name__)

DEFAULT_MODEL = PRIMARY_MODEL
DEFAULT_PERSONA = "người Việt Nam bình thường, đủ độ tuổi và nghề nghiệp, phần lớn trả lời trên điện thoại"
MAX_PER_REQUEST = 50
MAX_POOL_SIZE = 500

# Lỗi Gemini đã dịch sang tiếng Việt (giữ mã HTTP để chuỗi key chuyển key) — xem gemini_call
GeminiServiceError = GeminiCallError


class GeminiKeyMissingError(GeminiServiceError):
    pass


class GeneratedAnswersResponse(BaseModel):
    answers: list[str]


# Dấu hiệu văn AI mà người trả lời khảo sát gần như không dùng (SPEC-022)
AI_PHRASES = (
    "nâng cao trải nghiệm", "tối ưu hóa", "đa dạng hóa", "vượt trội", "hài lòng tuyệt đối", "điểm cộng lớn",
    "góp phần", "mang lại giá trị", "đáp ứng tốt nhu cầu", "không ngừng cải thiện", "một cách hiệu quả",
)


def build_prompt(
    question_title: str,
    survey_context: str,
    count: int,
    persona_hint: str,
    avoid: list[str],
    reference_examples: list[str] | None = None,
) -> str:
    """Câu lệnh để Gemini viết như NHIỀU người thật khác nhau, không như một trợ lý AI (SPEC-022).

    Tỷ lệ độ dài / câu qua loa theo nghiên cứu câu hỏi mở (Pew: trả lời trên điện thoại ~80 ký tự;
    DISQO, GESIS: "không có / không biết" là câu trả lời hợp lệ, hay gặp). Chữ hoa, dấu câu, viết tắt,
    gõ không dấu do app tự thêm theo kiểu gõ của từng người (services/humanize) nên ở đây chỉ cần nội dung.
    """
    has_refs = bool(reference_examples and any(ex.strip() for ex in reference_examples))
    ref_block = ""
    if has_refs:
        refs = "\n".join(f"- {ex[:200]}" for ex in (reference_examples or [])[:20] if ex.strip())
        ref_block = (
            "\nDưới đây là các câu trả lời THẬT từ người đã điền khảo sát này trước đó "
            "(đầu danh sách là những ý được nhắc nhiều nhất):\n"
            f"{refs}\n"
            "BẮT BUỘC bám sát bối cảnh thật từ danh sách mẫu trên:\n"
            "- KHUYẾN KHÍCH nhắc lại đúng tên sản phẩm, phim, vai diễn, bài hát, nhân vật, cuộc thi, sự kiện, chủ đề "
            "CÓ THẬT xuất hiện trong mẫu (TUYỆT ĐỐI KHÔNG tự bịa thêm tên bài hát/phim/sự kiện lạ không có trong mẫu; "
            "không né tên thật để viết chung chung).\n"
            "- Mỗi người viết theo cách diễn đạt, độ dài và góc nhìn riêng của họ; TUYỆT ĐỐI KHÔNG chép nguyên văn "
            "từng chữ một câu mẫu ở trên.\n"
        )
    avoid_block = ""
    if avoid:
        sample = "\n".join(f"- {answer}" for answer in avoid[-30:])
        avoid_block = f"\nKHÔNG lặp lại, KHÔNG chép lại nguyên văn hay viết na ná các câu đã có:\n{sample}\n"
    banned = ", ".join(f'"{phrase}"' for phrase in AI_PHRASES)
    if has_refs:
        rules = [
            "Mỗi câu PHẢI trả lời TRỰC TIẾP và ĐÚNG TRỌNG TÂM câu hỏi (VD nếu câu hỏi yêu cầu kể tên sản phẩm/vai diễn "
            "thì phải nêu đúng tên/nội dung có thật trong mẫu, không viết câu góp ý lạc đề).",
            "Độ dài và sắc thái giống người trả lời thật trong mẫu: xen kẽ câu rất ngắn (1–5 từ), câu vừa (6–15 từ) "
            "và vài câu dài hơn nêu ấn tượng cụ thể.",
            "Khoảng 1/10 trả lời ngắn kiểu chưa nhớ rõ / không có ý kiến PHÙ HỢP ĐÚNG CÂU HỎI (VD nếu hỏi kể tên thì "
            "'không nhớ rõ tên', 'mình không nhớ cụ thể'; nếu hỏi góp ý thì 'chưa có góp ý gì').",
            "Văn nói đời thường như nhắn tin: được dùng 'thì', 'kiểu', 'cũng', 'hơi', 'chắc', 'nói chung', câu cụt, "
            "không cần đủ chủ ngữ vị ngữ.",
            "TUYỆT ĐỐI KHÔNG: gạch đầu dòng, đánh số, ngoặc kép, gạch ngang dài, chấm than; không mở đầu bằng "
            "'Theo tôi' / 'Tôi nghĩ rằng'; không nhắc lại câu hỏi; không viết như chuyên gia hay quảng cáo; "
            f"không dùng các cụm sáo rỗng: {banned}.",
            "Viết tiếng Việt có dấu bình thường (app tự xử lý chữ hoa, dấu câu, viết tắt).",
        ]
    else:
        rules = [
            "Mỗi câu PHẢI trả lời TRỰC TIẾP và ĐÚNG TRỌNG TÂM nội dung câu hỏi.",
            "Độ dài rất khác nhau: khoảng 1/3 chỉ 1–5 từ, khoảng 2/5 từ 6–15 từ, phần còn lại dài hơn kể trải nghiệm cụ thể.",
            "Khoảng 1/8 trả lời qua loa / không có ý kiến PHÙ HỢP ĐÚNG NGỮ CẢNH CÂU HỎI (tránh câu lạc đề với câu hỏi).",
            "Quan điểm khác nhau: có người khen, có người chê thẳng, có người trung lập; mỗi người chỉ nói 1–2 ý họ quan tâm.",
            "Văn nói đời thường như nhắn tin: được dùng 'thì', 'kiểu', 'cũng', 'hơi', 'chắc', 'nói chung', câu cụt, "
            "không cần đủ chủ ngữ vị ngữ.",
            "TUYỆT ĐỐI KHÔNG: gạch đầu dòng, đánh số, ngoặc kép, gạch ngang dài, chấm than; không mở đầu bằng "
            "'Theo tôi' / 'Tôi nghĩ rằng'; không nhắc lại câu hỏi; không viết như chuyên gia hay quảng cáo; "
            f"không dùng các cụm sáo rỗng: {banned}.",
            "Viết tiếng Việt có dấu bình thường (app tự xử lý chữ hoa, dấu câu, viết tắt).",
        ]
    bullet_list = "\n".join(f"- {rule}" for rule in rules)
    return (
        f'Khảo sát chủ đề: "{survey_context}".\n'
        f'Câu hỏi tự luận: "{question_title}".\n'
        f"Hãy viết đúng {count} câu trả lời của {count} NGƯỜI KHÁC NHAU ({persona_hint}), "
        "như họ thật sự gõ vào ô trả lời:\n"
        f"{bullet_list}"
        f"{ref_block}"
        f"{avoid_block}"
    )


def _parse_answers(response: Any) -> list[str]:
    parsed = getattr(response, "parsed", None)
    try:
        if isinstance(parsed, GeneratedAnswersResponse):
            return parsed.answers
        if isinstance(parsed, dict):
            return GeneratedAnswersResponse.model_validate(parsed).answers
        text = getattr(response, "text", None)
        if text:
            return GeneratedAnswersResponse.model_validate(json.loads(text)).answers
    except (ValidationError, json.JSONDecodeError) as exc:
        raise GeminiServiceError(f"Gemini trả về dữ liệu không đúng định dạng: {exc}") from exc
    raise GeminiServiceError("Gemini không trả về câu trả lời nào.")


async def _generate_once(
    client: genai.Client, model: str, prompt: str, *, max_retries: int, sleep: Sleep
) -> list[str]:
    response = await generate_json(
        client, model, prompt, GeneratedAnswersResponse, temperature=0.9, max_retries=max_retries, sleep=sleep
    )
    return _parse_answers(response)


async def generate_answer_pool(
    question_title: str,
    survey_context: str,
    sample_count: int = 50,
    persona_hint: str = DEFAULT_PERSONA,
    *,
    reference_examples: list[str] | None = None,
    api_key: str | None = None,
    client: genai.Client | None = None,
    model: str = DEFAULT_MODEL,
    max_retries: int = 3,
    sleep: Sleep = asyncio.sleep,
) -> list[str]:
    """Sinh `sample_count` câu trả lời khác nhau, chia lô tối đa 50 câu/lần gọi."""
    if not question_title.strip():
        raise GeminiServiceError("Thiếu nội dung câu hỏi.")
    if not 1 <= sample_count <= MAX_POOL_SIZE:
        raise GeminiServiceError(f"Số câu cần sinh phải trong khoảng 1–{MAX_POOL_SIZE}.")

    clean_refs = [r.strip() for r in (reference_examples or []) if r and r.strip()][:20]

    async def with_client(active: genai.Client) -> list[str]:
        return await _pool_with_client(
            active, question_title, survey_context, sample_count, persona_hint, clean_refs, model, max_retries, sleep
        )

    if client is not None:
        return await with_client(client)
    if api_key:
        return await with_client(genai.Client(api_key=api_key.strip()))
    return await run_with_keys(with_client)


async def _pool_with_client(
    client: genai.Client, question_title: str, survey_context: str, sample_count: int,
    persona_hint: str, reference_examples: list[str], model: str, max_retries: int, sleep: Sleep,
) -> list[str]:
    answers: list[str] = []
    # Khởi tạo seen bằng chính các câu tham khảo từ Sheet để chặn tuyệt đối việc AI chép nguyên văn câu cũ
    seen: set[str] = {clean_ai_text(r).casefold() for r in reference_examples if r}
    max_rounds = -(-sample_count // MAX_PER_REQUEST) + 2  # thêm 2 lượt bù câu trùng
    for _ in range(max_rounds):
        need = min(MAX_PER_REQUEST, sample_count - len(answers))
        if need <= 0:
            break
        prompt = build_prompt(
            question_title, survey_context or question_title, need, persona_hint, answers, reference_examples
        )
        for raw in await _generate_once(client, model, prompt, max_retries=max_retries, sleep=sleep):
            cleaned = clean_ai_text(str(raw))
            key_norm = cleaned.casefold()
            if cleaned and key_norm not in seen:
                seen.add(key_norm)
                answers.append(cleaned)

    if not answers:
        raise GeminiServiceError("Gemini không sinh được câu trả lời nào.")
    return answers[:sample_count]
