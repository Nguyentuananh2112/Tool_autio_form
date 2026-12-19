"""Chuỗi key Gemini, key nhúng lúc build và lời gọi có thử lại / model dự phòng."""

from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from google.genai import errors

from app.core import build_secrets
from app.services import gemini_keys
from app.services.gemini_call import MODEL_CHAIN, GeminiCallError, generate_json
from app.services.gemini_keys import (
    COOLDOWN_STEPS_SECONDS,
    AiKeysUnavailableError,
    AiUnreachableError,
    KeyCooldownTracker,
    KeySlot,
    KeyState,
    reset_cooldowns,
    run_with_keys,
)

KEYS = [(KeySlot.USER, "user-key"), (KeySlot.SHARED, "shared-key"), (KeySlot.BACKUP, "backup-key")]
FULL_KEYS = [
    (KeySlot.USER, None),
    (KeySlot.PRIMARY_1, "p1"),
    (KeySlot.PRIMARY_2, "p2"),
    (KeySlot.SHARED, "current"),
    (KeySlot.BACKUP, None),
]


@pytest.fixture(autouse=True)
def _clean_cooldowns() -> None:
    reset_cooldowns()


def _api_error(code: int) -> errors.APIError:
    return errors.APIError(code, {"error": {"message": f"lỗi {code}"}})


def _caller(outcomes: dict[str, Any]):
    used: list[str] = []

    async def call(client: str) -> str:
        used.append(client)
        outcome = outcomes[client]
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    return call, used


# ------------------------------------------------------------------ build secrets
@pytest.mark.parametrize("key", ["AIzaSyABC123", "AQ.FakeKeyOnlyForTests-000", "k"])
def test_ma_hoa_khu_lai_dung_key(key: str) -> None:
    blob = build_secrets.encode(key)
    assert key not in blob and build_secrets.decode(blob) == key


def test_giai_ma_chuoi_rong_la_none() -> None:
    assert build_secrets.decode("") is None


def test_khong_co_file_key_nhung_thi_khong_co_key(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    monkeypatch.setitem(sys.modules, "app.core._build_secrets", None)  # import sẽ báo ImportError
    assert build_secrets.embedded_keys() == (None, None)


def test_doc_key_nhung_tu_file_sinh_luc_build(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    from types import ModuleType

    fake = ModuleType("app.core._build_secrets")
    fake.PRIMARY_1, fake.PRIMARY_2 = build_secrets.encode("p1-key"), build_secrets.encode("p2-key")
    fake.SHARED, fake.BACKUP = build_secrets.encode("shared-123"), ""
    monkeypatch.setitem(sys.modules, "app.core._build_secrets", fake)
    import app.core as core

    monkeypatch.setattr(core, "_build_secrets", fake, raising=False)
    assert build_secrets.embedded_primary_keys() == ("p1-key", "p2-key")
    assert build_secrets.embedded_keys() == ("shared-123", None)


def test_candidate_keys_thu_tu_va_dung_key_dev_lam_key_chung(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_keys.secret_store, "get_gemini_api_key", lambda: "u")
    monkeypatch.setattr(gemini_keys, "embedded_primary_keys", lambda: ("ep1", None))
    monkeypatch.setattr(gemini_keys, "embedded_keys", lambda: (None, "b"))
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "GEMINI_PRIMARY_KEY_1", "dev-p1")
    monkeypatch.setattr(get_settings(), "GEMINI_PRIMARY_KEY_2", "dev-p2")
    monkeypatch.setattr(get_settings(), "GEMINI_API_KEY", "dev")
    monkeypatch.setattr(get_settings(), "GEMINI_BACKUP_KEY", None)
    assert gemini_keys.candidate_keys() == [
        (KeySlot.USER, "u"),
        (KeySlot.PRIMARY_1, "ep1"),
        (KeySlot.PRIMARY_2, "dev-p2"),
        (KeySlot.SHARED, "dev"),
        (KeySlot.BACKUP, "b"),
    ]


def test_key_nhung_uu_tien_hon_key_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini_keys.secret_store, "get_gemini_api_key", lambda: None)
    monkeypatch.setattr(gemini_keys, "embedded_primary_keys", lambda: (None, None))
    monkeypatch.setattr(gemini_keys, "embedded_keys", lambda: ("s", None))
    keys = dict(gemini_keys.candidate_keys())
    assert keys[KeySlot.SHARED] == "s"


# ------------------------------------------------------------------ chain
async def test_dung_key_dau_tien_thanh_cong() -> None:
    call, used = _caller({"user-key": "ok"})
    assert await run_with_keys(call, keys=KEYS, client_factory=lambda k: k) == "ok"
    assert used == ["user-key"]


async def test_het_luot_chuyen_key_sau() -> None:
    call, used = _caller({"user-key": _api_error(429), "shared-key": GeminiCallError("hết", 429), "backup-key": "ok"})
    assert await run_with_keys(call, keys=KEYS, client_factory=lambda k: k) == "ok"
    assert used == ["user-key", "shared-key", "backup-key"]


@pytest.mark.parametrize("code", [400, 401, 403])
async def test_key_khong_hop_le_chuyen_key_sau(code: int) -> None:
    call, _ = _caller({"user-key": _api_error(code), "shared-key": "ok"})
    assert await run_with_keys(call, keys=KEYS, client_factory=lambda k: k) == "ok"


async def test_het_ca_chuoi_bao_trang_thai_tung_key() -> None:
    call, _ = _caller({"shared-key": _api_error(429), "backup-key": _api_error(403)})
    keys = [(KeySlot.USER, None), *KEYS[1:]]
    with pytest.raises(AiKeysUnavailableError, match="Hết lượt AI") as info:
        await run_with_keys(call, keys=keys, client_factory=lambda k: k)
    assert [(a.slot, a.state) for a in info.value.attempts] == [
        (KeySlot.USER, KeyState.MISSING), (KeySlot.SHARED, KeyState.EXHAUSTED), (KeySlot.BACKUP, KeyState.INVALID),
    ]


async def test_chua_co_key_nao() -> None:
    call, used = _caller({})
    with pytest.raises(AiKeysUnavailableError, match="Chưa có API key"):
        await run_with_keys(call, keys=[(s, None) for s, _ in KEYS], client_factory=lambda k: k)
    assert used == []


async def test_key_trung_nhau_chi_thu_mot_lan() -> None:
    call, used = _caller({"same": _api_error(429)})
    with pytest.raises(AiKeysUnavailableError):
        await run_with_keys(call, keys=[(KeySlot.USER, "same"), (KeySlot.SHARED, "same")], client_factory=lambda k: k)
    assert used == ["same"]


async def test_mat_mang_bao_loi_rieng_khong_doi_key() -> None:
    call, used = _caller({"user-key": httpx.ConnectError("offline")})
    with pytest.raises(AiUnreachableError, match="mạng"):
        await run_with_keys(call, keys=KEYS, client_factory=lambda k: k)
    assert used == ["user-key"]


async def test_loi_khac_khong_nuot() -> None:
    call, _ = _caller({"user-key": ValueError("bug")})
    with pytest.raises(ValueError, match="bug"):
        await run_with_keys(call, keys=KEYS, client_factory=lambda k: k)


async def test_hai_key_chinh_het_chuyen_sang_key_hien_tai_va_tu_hoi_lai() -> None:
    """2 key chính hết (429) → tạm nghỉ & chạy key hiện tại → hết cooldown tự thử lại và dùng tiếp 2 key chính."""
    now = [1000.0]
    tracker = KeyCooldownTracker()

    # Lần 1: p1 và p2 đều hết lượt (429) → chuyển sang current thành công
    call1, used1 = _caller({"p1": _api_error(429), "p2": _api_error(429), "current": "ok-current"})
    assert await run_with_keys(call1, keys=FULL_KEYS, client_factory=lambda k: k, cooldown=tracker, clock=lambda: now[0]) == "ok-current"
    assert used1 == ["p1", "p2", "current"]

    # Lần 2 (10 giây sau, p1 & p2 đang tạm nghỉ): đi thẳng sang current, không đập lại 429 vào p1/p2
    now[0] += 10.0
    call2, used2 = _caller({"p1": "early", "p2": "early", "current": "ok-current-2"})
    assert await run_with_keys(call2, keys=FULL_KEYS, client_factory=lambda k: k, cooldown=tracker, clock=lambda: now[0]) == "ok-current-2"
    assert used2 == ["current"]

    # Lần 3 (sau 60 giây hết cooldown bước 1): tự thử lại p1 trước → p1 đã hồi → dùng lại p1 & xóa cooldown!
    now[0] += COOLDOWN_STEPS_SECONDS[0]
    call3, used3 = _caller({"p1": "ok-p1-recovered", "current": "unused"})
    assert await run_with_keys(call3, keys=FULL_KEYS, client_factory=lambda k: k, cooldown=tracker, clock=lambda: now[0]) == "ok-p1-recovered"
    assert used3 == ["p1"]
    assert not tracker.is_cooling("p1", now[0])

    # Lần 4 (p1 đã hồi, lần sau tiếp tục dùng p1 bình thường)
    now[0] += 5.0
    call4, used4 = _caller({"p1": "ok-p1-again"})
    assert await run_with_keys(call4, keys=FULL_KEYS, client_factory=lambda k: k, cooldown=tracker, clock=lambda: now[0]) == "ok-p1-again"
    assert used4 == ["p1"]


async def test_key_chinh_van_429_sau_cooldown_thi_tang_thoi_gian_nghi_nhung_khong_bo_vinh_vien() -> None:
    now = [0.0]
    tracker = KeyCooldownTracker()

    # Lần 1 bị 429 → nghỉ 60s
    call1, _ = _caller({"p1": _api_error(429), "p2": "ok-p2"})
    assert await run_with_keys(call1, keys=FULL_KEYS, client_factory=lambda k: k, cooldown=tracker, clock=lambda: now[0]) == "ok-p2"
    assert tracker.is_cooling("p1", 59.0) and not tracker.is_cooling("p1", 60.0)

    # Sau 60s thử lại p1 vẫn 429 → nâng lên 300s (5 phút)
    now[0] = 60.0
    call2, used2 = _caller({"p1": _api_error(429), "p2": "ok-p2-2"})
    assert await run_with_keys(call2, keys=FULL_KEYS, client_factory=lambda k: k, cooldown=tracker, clock=lambda: now[0]) == "ok-p2-2"
    assert used2 == ["p1", "p2"]
    assert tracker.is_cooling("p1", 359.0) and not tracker.is_cooling("p1", 360.0)


async def test_key_hien_tai_cung_het_thi_thu_lai_key_chinh_dang_tam_nghi_truoc_khi_bao_loi() -> None:
    now = [100.0]
    tracker = KeyCooldownTracker()
    tracker.mark_exhausted("p1", 100.0)
    tracker.mark_exhausted("p2", 100.0)

    # 5s sau: current cũng 429 → app vẫn thăm dò lại p1/p2 phòng đã hồi sớm!
    now[0] = 105.0
    call, used = _caller({"current": _api_error(429), "p1": "recovered-early"})
    assert await run_with_keys(call, keys=FULL_KEYS, client_factory=lambda k: k, cooldown=tracker, clock=lambda: now[0]) == "recovered-early"
    assert used == ["current", "p1"]


# ------------------------------------------------------------------ generate_json
class _Models:
    def __init__(self, outcomes: list[Any]) -> None:
        self.outcomes = outcomes
        self.models: list[str] = []

    async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
        self.models.append(model)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def _client(outcomes: list[Any]) -> tuple[Any, _Models]:
    models = _Models(outcomes)
    return SimpleNamespace(aio=SimpleNamespace(models=models)), models


async def _no_sleep(_: float) -> None:
    return None


async def test_truc_trac_ngan_500_thu_lai_cung_model() -> None:
    client, models = _client([_api_error(500), "ok"])
    assert await generate_json(client, "m", "p", dict, temperature=0, sleep=_no_sleep) == "ok"
    assert models.models == ["m", "m"]


def test_model_chinh_la_3_5_flash_lite_va_cau_hinh_mac_dinh_khop() -> None:
    """RISK-013 (2026-12-19): 3.5-flash-lite là model chính, các model Lite nhanh kế tiếp, Flash chậm đứng sau."""
    from app.core.config import Settings
    from app.services.gemini_call import PRIMARY_MODEL
    from app.services.gemini_service import DEFAULT_MODEL

    assert MODEL_CHAIN[:3] == ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.1-flash-lite")
    assert {"gemini-3.5-flash", "gemini-flash-latest"} <= set(MODEL_CHAIN[3:])
    assert Settings.model_fields["GEMINI_MODEL"].default == PRIMARY_MODEL == DEFAULT_MODEL


async def test_model_cau_hinh_cu_van_di_qua_model_chinh_khi_qua_tai() -> None:
    """Máy còn GEMINI_MODEL=gemini-flash-latest (bản cũ / .env) → 503 thì chuyển sang 3.5-flash-lite trước."""
    client, models = _client([_api_error(503), "ok"])
    assert await generate_json(client, "gemini-flash-latest", "p", dict, temperature=0, sleep=_no_sleep) == "ok"
    assert models.models == ["gemini-flash-latest", "gemini-3.5-flash-lite"]


async def test_model_cham_3_5_flash_duoc_cho_lau_hon_gioi_han_chung() -> None:
    """Đo thật: 3.5-flash đọc form 53 câu mất 48 giây — không được cắt ở giới hạn chung."""
    import asyncio

    calls: list[str] = []

    async def generate_content(*, model: str, contents: str, config: Any) -> Any:
        calls.append(model)
        if model != "gemini-3.5-flash":
            raise _api_error(503)
        await asyncio.sleep(0.1)  # chậm hơn giới hạn chung 0,05 giây
        return "ok"

    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
    result = await generate_json(
        client, "gemini-3.5-flash-lite", "p", dict, temperature=0, sleep=_no_sleep, timeout=0.05
    )
    assert result == "ok" and calls[-1] == "gemini-3.5-flash"


async def test_het_tong_thoi_gian_thi_dung_va_bao_qua_tai() -> None:
    import asyncio

    calls: list[str] = []

    async def generate_content(*, model: str, contents: str, config: Any) -> Any:
        calls.append(model)
        await asyncio.sleep(5)

    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
    with pytest.raises(GeminiCallError, match="quá tải") as info:
        await generate_json(client, "m", "p", dict, temperature=0, sleep=_no_sleep, timeout=0.05, budget=0.12)
    assert info.value.code == 503 and len(calls) < len(MODEL_CHAIN) + 1


async def test_qua_tai_503_chuyen_ngay_model_du_phong() -> None:
    """Đo thật: khi Flash quá tải mỗi lần 503 mất 10–100 giây → không thử lại cùng model."""
    client, models = _client([_api_error(503), "ok"])
    assert await generate_json(client, "m", "p", dict, temperature=0, sleep=_no_sleep) == "ok"
    assert models.models == ["m", MODEL_CHAIN[0]]


async def test_khong_tra_loi_qua_han_chuyen_model_du_phong() -> None:
    import asyncio

    calls: list[str] = []

    async def generate_content(*, model: str, contents: str, config: Any) -> Any:
        calls.append(model)
        if len(calls) == 1:
            await asyncio.sleep(5)
        return "ok"

    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
    assert await generate_json(client, "m", "p", dict, temperature=0, sleep=_no_sleep, timeout=0.05) == "ok"
    assert calls == ["m", MODEL_CHAIN[0]]


async def test_model_ngung_ho_tro_404_chuyen_ngay() -> None:
    client, models = _client([_api_error(404), "ok"])
    assert await generate_json(client, "gemini-2.5-flash", "p", dict, temperature=0, sleep=_no_sleep) == "ok"
    assert models.models == ["gemini-2.5-flash", MODEL_CHAIN[0]]


async def test_het_luot_chi_thu_lai_mot_lan_roi_bao_ma_429() -> None:
    client, models = _client([_api_error(429), _api_error(429)])
    with pytest.raises(GeminiCallError) as info:
        await generate_json(client, "m", "p", dict, temperature=0, sleep=_no_sleep)
    assert info.value.code == 429 and len(models.models) == 2


async def test_key_sai_khong_thu_lai() -> None:
    client, models = _client([_api_error(400)])
    with pytest.raises(GeminiCallError, match="API key") as info:
        await generate_json(client, "m", "p", dict, temperature=0, sleep=_no_sleep)
    assert info.value.code == 400 and models.models == ["m"]


async def test_moi_model_deu_qua_tai_bao_loi_de_hieu() -> None:
    client, _ = _client([_api_error(503)] * 40)
    with pytest.raises(GeminiCallError, match="quá tải") as info:
        await generate_json(client, "m", "p", dict, temperature=0, sleep=_no_sleep)
    assert info.value.code == 503


async def test_moi_model_qua_tai_cho_roi_di_lai_ca_chuoi() -> None:
    waits: list[float] = []

    async def record_sleep(seconds: float) -> None:
        waits.append(seconds)

    client, models = _client([_api_error(503)] * (1 + len(MODEL_CHAIN)) + ["ok"])  # cả chuỗi "m" + dự phòng
    assert await generate_json(client, "m", "p", dict, temperature=0, sleep=record_sleep) == "ok"
    assert models.models == ["m", *MODEL_CHAIN, "m"]
    assert waits == [10.0]
