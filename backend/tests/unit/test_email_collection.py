"""Unit tests cho #1 Thu thập email (RISK-003): parser, email_gen, payload HTTPX & URL Playwright."""

from __future__ import annotations

import numpy as np
import pytest

from app.schemas.campaign_schema import EmailConfig
from app.schemas.form_schema import EmailCollectionMode, QuestionType
from app.services.fb_data_parser import parse_fb_public_load_data
from app.services.form_errors import FormRequiresLoginError
from app.services.spss.answers import build_payload_tuples
from app.services.spss.email_gen import generate_emails, is_valid_email
from app.services.spss.generator import SurveyDataGenerator
from app.services.spss.validation import GeneratorConfigError
from app.workers.playwright_fallback import build_prefill_url
from tests.unit.spss_factories import form, option, question, section


def _raw_with_email_code(code: int | None) -> list:
    settings = [None, 0, None, None, None, None, code] if code is not None else None
    form_info = ["Mô tả", [[100, "Câu 1", None, 2, [[1001, [["A"], ["B"]], 1]]]], None, None, None, None, None, None, "Form Email", None, settings]
    return [None, form_info, "/forms"]


def test_parser_nhan_dien_che_do_thu_thap_email() -> None:
    s_none = parse_fb_public_load_data(_raw_with_email_code(1), view_url="https://docs.google.com/forms/d/e/x/viewform", submit_url="https://docs.google.com/forms/d/e/x/formResponse", fbzx="1")
    assert s_none.email_collection == EmailCollectionMode.NONE

    s_resp = parse_fb_public_load_data(_raw_with_email_code(3), view_url="https://docs.google.com/forms/d/e/x/viewform", submit_url="https://docs.google.com/forms/d/e/x/formResponse", fbzx="1")
    assert s_resp.email_collection == EmailCollectionMode.RESPONDER_INPUT

    with pytest.raises(FormRequiresLoginError, match="Thu thập email đã xác minh"):
        parse_fb_public_load_data(_raw_with_email_code(2), view_url="https://docs.google.com/forms/d/e/x/viewform", submit_url="https://docs.google.com/forms/d/e/x/formResponse", fbzx="1")


def test_sinh_email_tu_nhien_khong_trung_va_ho_tro_duoi_tuy_chinh() -> None:
    emails = generate_emails(100, np.random.default_rng(42), domains=["@st.neu.edu.vn", "gmail.com"])
    assert len(emails) == 100
    assert len(set(emails)) == 100
    assert all(is_valid_email(e) for e in emails)
    assert any(e.endswith("@st.neu.edu.vn") for e in emails)


def test_generator_va_payload_kem_email_address() -> None:
    base = form([section(0, None)], [question("1001", QuestionType.MULTIPLE_CHOICE, [option("A"), option("B")], required=True)])
    structure = base.model_copy(update={"email_collection": EmailCollectionMode.RESPONDER_INPUT})

    gen = SurveyDataGenerator(structure, seed=7)
    responses = gen.generate(5)
    assert all(r.email and is_valid_email(r.email) for r in responses)
    assert len({r.email for r in responses}) == 5

    tuples = build_payload_tuples(responses[0], "fbzx-1")
    assert ("emailAddress", responses[0].email) in tuples

    prefill = build_prefill_url(structure, responses[0])
    assert "emailAddress=" in prefill


def test_che_do_custom_email_rong_bi_chan_luc_validate() -> None:
    base = form([section(0, None)], [question("1001", QuestionType.MULTIPLE_CHOICE, [option("A")], required=True)])
    structure = base.model_copy(update={"email_collection": EmailCollectionMode.RESPONDER_INPUT})
    gen = SurveyDataGenerator(structure, email_config=EmailConfig(mode="CUSTOM", custom_emails=["khong-hop-le"]))
    with pytest.raises(GeneratorConfigError, match="email hợp lệ"):
        gen.validate()
