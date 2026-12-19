"""Unit test cho sheet_profiler + blender (cả 3 trường hợp TH 1 / TH 2 / TH 3, SPSS, PII, câu nhạy cảm)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.schemas.advisor_schema import BlendStrength, DataTier, QuestionKind, QuestionSourceBadge
from app.schemas.form_schema import (
    OTHER_OPTION_VALUE,
    NavigationAction,
    ParsedFormStructure,
    ParsedOption,
    ParsedQuestion,
    ParsedSection,
    QuestionType,
)
from app.services.advisor.ai_advisor import AiPriorMap, CleanQuestionPrior
from app.services.advisor.blender import build_suggestion
from app.services.advisor.sheet_profiler import detect_question_kind, detect_sensitive, profile_table


def _build_survey() -> ParsedFormStructure:
    grid_opts = [ParsedOption(label=str(i), value=str(i)) for i in range(1, 6)]
    return ParsedFormStructure(
        title="Khảo sát mẫu tổng hợp",
        view_url="https://docs.google.com/forms/d/e/x/viewform",
        submit_url="https://docs.google.com/forms/d/e/x/formResponse",
        total_pages=2,
        sections=[
            ParsedSection(page_index=0, section_item_id=None, title="Thông tin chung"),
            ParsedSection(page_index=1, section_item_id=200, title="Đánh giá", navigation_action=NavigationAction.SUBMIT),
        ],
        questions=[
            ParsedQuestion(
                item_id=1, entry_id="101", title="Giới tính của bạn?", type_id=QuestionType.MULTIPLE_CHOICE,
                type_name="MULTIPLE_CHOICE", page_index=0, is_required=True,
                options=[ParsedOption(label=v, value=v) for v in ("Nam", "Nữ", "Khác")],
            ),
            ParsedQuestion(
                item_id=2, entry_id="102", title="Nghề nghiệp hiện tại?", type_id=QuestionType.MULTIPLE_CHOICE,
                type_name="MULTIPLE_CHOICE", page_index=0, is_required=True,
                options=[
                    ParsedOption(label="Sinh viên", value="Sinh viên"),
                    ParsedOption(label="Văn phòng", value="Văn phòng"),
                    ParsedOption(label="Mục khác", value=OTHER_OPTION_VALUE, is_other=True),
                ],
            ),
            ParsedQuestion(
                item_id=3, entry_id="103", title="Bạn biết qua kênh nào? (tối đa 2)",
                type_id=QuestionType.CHECKBOX, type_name="CHECKBOX", page_index=0, is_required=True,
                is_multi_select=True,
                options=[ParsedOption(label=v, value=v) for v in ("TikTok", "Facebook", "YouTube", "Báo chí")],
            ),
            *[
                ParsedQuestion(
                    item_id=10 + i, entry_id=f"20{i}", title=f"Đánh giá chất lượng [{label}]",
                    type_id=QuestionType.GRID, type_name="GRID", page_index=1, is_required=True,
                    grid_item_id=500, grid_title="Đánh giá chất lượng", row_label=label, options=grid_opts,
                )
                for i, label in enumerate(("Chân thành", "Gần gũi", "Sáng tạo", "Chuyên nghiệp"), start=1)
            ],
            ParsedQuestion(
                item_id=20, entry_id="301", title="Góp ý thêm (không bắt buộc)",
                type_id=QuestionType.SHORT_ANSWER, type_name="SHORT_ANSWER", page_index=1, is_required=False,
            ),
            ParsedQuestion(
                item_id=21, entry_id="401", title="Bạn nhận form khảo sát này từ ai?",
                type_id=QuestionType.MULTIPLE_CHOICE, type_name="MULTIPLE_CHOICE", page_index=1, is_required=True,
                options=[ParsedOption(label=v, value=v) for v in ("Thành viên A", "Thành viên B", "Thành viên C")],
            ),
        ],
    )


def _ai_prior() -> AiPriorMap:
    return AiPriorMap(
        questions={
            "101": CleanQuestionPrior(kind=QuestionKind.CATEGORICAL, probs={"Nam": 0.44, "Nữ": 0.54, "Khác": 0.02}),
            "102": CleanQuestionPrior(kind=QuestionKind.CATEGORICAL, probs={"Sinh viên": 0.6, "Văn phòng": 0.4, OTHER_OPTION_VALUE: 0.0}),
            "103": CleanQuestionPrior(kind=QuestionKind.MULTI_SELECT, probs={"TikTok": 0.7, "Facebook": 0.6, "YouTube": 0.4, "Báo chí": 0.1}, max_checked=2),
        },
        grid_means={500: 4.0},
        model="gemini-test",
    )


def test_phan_loai_cau_hoi_va_bat_cau_nhay_cam() -> None:
    form = _build_survey()
    assert detect_question_kind(form.get_question("101")) == QuestionKind.CATEGORICAL
    assert detect_question_kind(form.get_question("201")) == QuestionKind.ORDINAL
    assert detect_question_kind(form.get_question("103")) == QuestionKind.MULTI_SELECT
    assert detect_sensitive(form.get_question("401")) is not None
    assert detect_sensitive(form.get_question("101")) is None


def test_th1_sheet_trong_dung_100_ai_prior() -> None:
    form = _build_survey()
    profile = profile_table(pd.DataFrame(), form)
    result = build_suggestion(form, profile, source_kind="AI_ONLY", ai_prior=_ai_prior())

    assert result.tier == DataTier.EMPTY and result.used_ai is True
    gender = next(q for q in result.questions if q.entry_id == "101")
    assert gender.source == QuestionSourceBadge.AI
    assert gender.rule.weights == {"Nam": 44.0, "Nữ": 54.0, "Khác": 2.0}
    assert sum(gender.rule.weights.values()) == 100.0
    assert "401" in result.sensitive_entries
    assert len(result.spss_groups) == 1 and result.spss_groups[0].mean == 4.0


def test_th2_sheet_it_dong_lam_muot_bayesian_tranh_0_phan_tram() -> None:
    form = _build_survey()
    # 12 dòng: 0 người chọn "Khác", 0 người chọn "Báo chí"
    rows = [
        {
            "Giới tính của bạn?": "Nữ" if i < 9 else "Nam",
            "Nghề nghiệp hiện tại?": "Sinh viên" if i < 10 else "Văn phòng",
            "Bạn biết qua kênh nào? (tối đa 2)": "TikTok, Facebook",
            "Đánh giá chất lượng [Chân thành]": 4,
            "Đánh giá chất lượng [Gần gũi]": 5 if i % 2 == 0 else 4,
            "Đánh giá chất lượng [Sáng tạo]": 4,
            "Đánh giá chất lượng [Chuyên nghiệp]": 4,
            "Góp ý thêm (không bắt buộc)": f"Nội dung ổn áp {i}" if i % 2 == 0 else None,
            "Bạn nhận form khảo sát này từ ai?": "Thành viên A",
        }
        for i in range(12)
    ]
    profile = profile_table(pd.DataFrame(rows), form)
    result = build_suggestion(form, profile, source_kind="FILE", ai_prior=_ai_prior(), blend_strength=BlendStrength.SMOOTH)

    assert result.tier == DataTier.SMALL and result.quality.zero_option_count > 0
    gender = next(q for q in result.questions if q.entry_id == "101")
    assert gender.source == QuestionSourceBadge.BLENDED
    assert gender.raw_weights["Khác"] == 0.0
    assert gender.weights_by_blend["SMOOTH"]["Khác"] >= 1.0
    # Mức STRICT phải bám Sheet (75% Nữ) sát hơn mức SMOOTH
    assert gender.weights_by_blend["STRICT"]["Nữ"] > gender.weights_by_blend["SMOOTH"]["Nữ"]
    assert sum(gender.rule.weights.values()) == 100.0
    # SPSS ở mẫu nhỏ giữ SD & Alpha ổn định thay vì tin mẫu 12 dòng
    assert result.spss_groups[0].std == 0.8 and result.spss_groups[0].alpha_target == 0.82


def test_th3_du_du_lieu_hoc_truc_tiep_spss_other_pii_va_straight_liner() -> None:
    form = _build_survey()
    rng = np.random.default_rng(42)
    rows = []
    for i in range(120):
        # Sinh 4 hàng lưới có tương quan dương thật (Alpha cao)
        base = rng.normal(4.0, 0.7)
        scores = [int(np.clip(round(base + rng.normal(0, 0.45)), 1, 5)) for _ in range(4)]
        # Thêm 10 dòng straight-liner (toàn 3-3-3-3) — chỉ 4 hàng < 6 nên không kích hoạt, test thêm
        text_val = None
        if i < 60:
            text_val = f"Sản phẩm sáng tạo và gần gũi số {i}"
        elif i == 60:
            text_val = "Liên hệ tôi qua 0912345678 hoặc test@gmail.com"  # PII phải bị lọc!
        job = "Sinh viên" if i < 70 else ("Văn phòng" if i < 110 else ("Giáo viên" if i % 2 == 0 else "giáo viên"))
        rows.append({
            "Giới tính của bạn?": "Nữ" if i < 84 else "Nam",  # 70% Nữ, 30% Nam, 0% Khác
            "Nghề nghiệp hiện tại?": job,
            "Bạn biết qua kênh nào? (tối đa 2)": "TikTok, Facebook" if i < 80 else "YouTube",
            "Đánh giá chất lượng [Chân thành]": scores[0],
            "Đánh giá chất lượng [Gần gũi]": scores[1],
            "Đánh giá chất lượng [Sáng tạo]": scores[2],
            "Đánh giá chất lượng [Chuyên nghiệp]": scores[3],
            "Góp ý thêm (không bắt buộc)": text_val,
            "Bạn nhận form khảo sát này từ ai?": "Thành viên A",
        })

    profile = profile_table(pd.DataFrame(rows), form)
    result = build_suggestion(form, profile, source_kind="SHEET_URL", ai_prior=None, keep_min_one_percent=False)

    assert result.tier == DataTier.SUFFICIENT and result.used_ai is False
    gender = next(q for q in result.questions if q.entry_id == "101")
    assert gender.source == QuestionSourceBadge.SHEET
    assert gender.rule.weights == {"Nam": 30.0, "Nữ": 70.0, "Khác": 0.0}
    assert gender.weights_with_floor["Khác"] == 1.0 and sum(gender.weights_with_floor.values()) == 100.0

    # Mục khác được gom biến thể hoa/thường và giữ tỷ lệ thật
    job_q = next(q for q in result.questions if q.entry_id == "102")
    assert job_q.rule.weights[OTHER_OPTION_VALUE] > 0
    assert len(job_q.rule.other_text_pool) == 1 and job_q.rule.other_text_pool[0].casefold() == "giáo viên"

    # Checkbox giữ đúng "tối đa 2" từ tiêu đề
    cb_q = next(q for q in result.questions if q.entry_id == "103")
    assert cb_q.rule.max_checked == 2

    # Câu tự luận không bắt buộc: 61/120 ≈ 51% answer_rate, PII bị lọc khỏi reference_examples
    text_q = next(q for q in result.questions if q.entry_id == "301")
    assert 45.0 <= text_q.rule.answer_rate <= 55.0
    assert len(text_q.reference_examples) > 0
    assert all("0912345678" not in ex and "gmail.com" not in ex for ex in text_q.reference_examples)
    assert result.text_with_examples == 1

    # Câu theo dõi nguồn bị gắn cờ thủ công
    src_q = next(q for q in result.questions if q.entry_id == "401")
    assert src_q.requires_manual_choice is True and src_q.source == QuestionSourceBadge.MANUAL

    # Nhóm SPSS được đề xuất với Alpha thực tế cao
    assert len(result.spss_groups) == 1
    g = result.spss_groups[0]
    assert g.n_effective == 120 and g.observed_alpha is not None and g.observed_alpha > 0.7
