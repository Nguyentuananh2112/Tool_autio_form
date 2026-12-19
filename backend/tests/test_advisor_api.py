"""API test cho Tự cấu hình nhanh (/forms/{id}/suggest-config) và reference_examples của /ai/generate-pool."""

from __future__ import annotations

import io
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import httpx
import pandas as pd
import pytest

from app.core.database import init_db
from app.main import create_app
from app.schemas.advisor_schema import QuestionKind
from app.services.advisor.ai_advisor import AiPriorMap, CleanQuestionPrior
from app.services.advisor.sheet_fetcher import SheetPrivateError
from app.services.form_parser import parse_form_html
from app.services.gemini_keys import AiKeysUnavailableError, KeyAttempt, KeySlot, KeyState
from app.services.gemini_service import GeneratedAnswersResponse, generate_answer_pool
from tests.api_helpers import FakeHttp
from tests.db_helpers import reset_database
from tests.fixtures.sample_form import FINAL_URL, build_html

FORM = parse_form_html(build_html(), FINAL_URL)
API = "/api/v1"


@pytest.fixture
async def client(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[httpx.AsyncClient]:
    async def fake_parse(url: str) -> Any:
        return FORM

    monkeypatch.setattr("app.api.form_router.parse_google_form", fake_parse)
    await init_db()
    app = create_app(runner_kwargs={"http_factory": lambda _: FakeHttp()})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c
    await reset_database()


async def _form(client: httpx.AsyncClient) -> str:
    return (await client.post(f"{API}/forms/parse", json={"url": "https://forms.gle/x"})).json()["id"]


def _csv_for_sample_form(n_rows: int) -> bytes:
    rows = []
    for i in range(n_rows):
        rows.append({
            "Giới tính": "Nữ" if i % 5 != 0 else "Nam",
            "Có dùng sản phẩm?": "Có" if i % 4 != 0 else "Không",
            "Ma trận hài lòng [HL1]": 4 if i % 2 == 0 else 5,
            "Ma trận hài lòng [HL2]": 4 if i % 3 != 0 else 5,
            "Ma trận hài lòng [HL3]": 4 if i % 2 == 0 else 3,
            "Ma trận hài lòng [HL4]": 5 if i % 2 == 0 else 4,
            "Kênh biết đến": "FB, TikTok",
            "Góp ý": f"Dịch vụ giao nhanh gọn lần {i}",
            "Mức độ quay lại": 4 if i % 2 == 0 else 5,
        })
    buf = io.StringIO()
    pd.DataFrame(rows).to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8-sig")


async def test_th1_khong_co_sheet_goi_ai_mot_lan(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []

    async def fake_run_with_keys(call: Any) -> AiPriorMap:
        calls.append(1)
        return AiPriorMap(
            questions={"1001": CleanQuestionPrior(kind=QuestionKind.CATEGORICAL, probs={"Nam": 0.45, "Nữ": 0.55})},
            model="gemini-test",
        )

    monkeypatch.setattr("app.services.advisor.service.run_with_keys", fake_run_with_keys)
    form_id = await _form(client)
    res = await client.post(f"{API}/forms/{form_id}/suggest-config", data={"target_audience": "Sinh viên Hà Nội"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert calls == [1] and body["tier"] == "EMPTY" and body["used_ai"] is True
    q1001 = next(q for q in body["questions"] if q["entry_id"] == "1001")
    assert q1001["rule"]["weights"] == {"Nam": 45.0, "Nữ": 55.0, "__other_option__": 0.0}


async def test_th1_sheet_chi_co_tieu_de_0_dong_khong_bao_loi(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_run_with_keys(call: Any) -> AiPriorMap:
        return AiPriorMap(model="gemini-test")

    monkeypatch.setattr("app.services.advisor.service.run_with_keys", fake_run_with_keys)
    form_id = await _form(client)
    empty_csv = "Dấu thời gian,Giới tính của bạn?\n".encode("utf-8")
    res = await client.post(
        f"{API}/forms/{form_id}/suggest-config",
        files={"file": ("empty.csv", empty_csv, "text/csv")},
    )
    assert res.status_code == 200, res.text
    assert res.json()["tier"] == "EMPTY" and res.json()["quality"]["total_rows"] == 0


async def test_th3_du_du_lieu_khong_goi_ai(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def must_not_call_ai(*_: Any, **__: Any) -> Any:
        raise AssertionError("TH 3 đủ dữ liệu KHÔNG được gọi Gemini!")

    monkeypatch.setattr("app.services.advisor.service.run_with_keys", must_not_call_ai)
    form_id = await _form(client)
    res = await client.post(
        f"{API}/forms/{form_id}/suggest-config",
        files={"file": ("responses.csv", _csv_for_sample_form(60), "text/csv")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["tier"] == "SUFFICIENT" and body["used_ai"] is False
    assert body["quality"]["valid_rows"] == 60
    assert len(body["spss_groups"]) == 1
    assert body["text_with_examples"] >= 1


async def test_sheet_rieng_tu_tra_403_code_sheet_private(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch(*_: Any, **__: Any) -> Any:
        raise SheetPrivateError("Sheet đang ở chế độ riêng tư.")

    monkeypatch.setattr("app.services.advisor.service.fetch_sheet_csv", fake_fetch)
    form_id = await _form(client)
    res = await client.post(
        f"{API}/forms/{form_id}/suggest-config",
        data={"sheet_url": "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit"},
    )
    assert res.status_code == 403
    assert res.json()["detail"]["code"] == "SHEET_PRIVATE"


async def test_link_khong_phai_google_sheets_tra_400(client: httpx.AsyncClient) -> None:
    form_id = await _form(client)
    res = await client.post(f"{API}/forms/{form_id}/suggest-config", data={"sheet_url": "https://evil.test/data.csv"})
    assert res.status_code == 400


async def test_het_luot_ai_o_th1_tra_429_de_mo_hop_thoai_key(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def exhausted(_: Any) -> Any:
        raise AiKeysUnavailableError([KeyAttempt(KeySlot.SHARED, KeyState.EXHAUSTED)])

    monkeypatch.setattr("app.services.advisor.service.run_with_keys", exhausted)
    form_id = await _form(client)
    res = await client.post(f"{API}/forms/{form_id}/suggest-config")
    assert res.status_code == 429 and res.json()["detail"]["code"] == "AI_KEYS_UNAVAILABLE"


async def test_gemini_generate_pool_dung_reference_examples_va_cam_trung(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_prompts: list[str] = []

    async def fake_generate_json(client: Any, model: str, prompt: str, schema: Any, **kwargs: Any) -> Any:
        captured_prompts.append(prompt)
        return SimpleNamespace(parsed=GeneratedAnswersResponse(answers=[
            "giao hàng nhanh lắm",  # trùng y hệt reference -> phải bị lọc bỏ!
            "đóng gói chắc chắn",
            "tư vấn nhiệt tình",
        ]))

    monkeypatch.setattr("app.services.gemini_service.generate_json", fake_generate_json)
    answers = await generate_answer_pool(
        "Cảm nhận của bạn?",
        "Khảo sát mua sắm",
        sample_count=2,
        reference_examples=["Giao hàng nhanh lắm", "Giá ổn"],
        client=object(),  # type: ignore[arg-type]
    )
    assert "Giao hàng nhanh lắm" in captured_prompts[0]
    assert "TUYỆT ĐỐI KHÔNG chép nguyên văn" in captured_prompts[0]
    assert answers == ["đóng gói chắc chắn", "tư vấn nhiệt tình"]
