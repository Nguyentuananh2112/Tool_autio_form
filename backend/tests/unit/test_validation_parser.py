"""Unit tests cho #2 Đọc & áp dụng Validation lõi của Google Form (meta[4])."""

from __future__ import annotations

from app.schemas.form_schema import QuestionType, ValidationKind
from app.services.spss.generator import SurveyDataGenerator
from app.services.validation_parser import parse_question_validation
from tests.unit.spss_factories import form, option, question, section


def test_parse_bon_loai_validation_pho_bien() -> None:
    v_num = parse_question_validation([[1, 7, ["18.0", "60.0"], "Nhập 18–60"]])
    assert v_num and v_num.kind == ValidationKind.NUMBER and v_num.min_value == 18.0 and v_num.max_value == 60.0

    v_cb = parse_question_validation([[7, 201, ["2"], "Tối đa 2"]])
    assert v_cb and v_cb.kind == ValidationKind.CHECKBOX and v_cb.max_checked == 2

    v_exact = parse_question_validation([[7, 204, ["3"]]])
    assert v_exact and v_exact.min_checked == 3 and v_exact.max_checked == 3

    v_len = parse_question_validation([[6, 203, ["5"], "Ít nhất 5 ký tự"]])
    assert v_len and v_len.kind == ValidationKind.LENGTH and v_len.min_length == 5

    v_email = parse_question_validation([[2, 102]])
    assert v_email and v_email.kind == ValidationKind.EMAIL

    v_regex = parse_question_validation([[4, 299, ["^\\d+$"], "Chỉ số"]])
    assert v_regex and v_regex.kind == ValidationKind.REGEX


def test_bo_sinh_tu_tuan_thu_validation_so_va_checkbox_khong_can_chinh_tay() -> None:
    q_num = question("1", QuestionType.SHORT_ANSWER, [], required=True).model_copy(
        update={"validation": parse_question_validation([[1, 7, ["18", "60"]]])}
    )
    q_cb = question("2", QuestionType.CHECKBOX, [option("A"), option("B"), option("C"), option("D")], required=True).model_copy(
        update={"validation": parse_question_validation([[7, 201, ["2"]]])}
    )
    structure = form([section(0, None)], [q_num, q_cb])
    gen = SurveyDataGenerator(structure, seed=11)
    # Không cần text_pool cho câu Số vẫn validate() qua!
    gen.validate()
    responses = gen.generate(30)
    for r in responses:
        num = int(r.answers["1"].values[0])
        assert 18 <= num <= 60
        assert 1 <= len(r.answers["2"].values) <= 2
