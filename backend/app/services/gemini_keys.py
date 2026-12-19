"""Chuỗi API key Gemini (SPEC-020 + ưu tiên 2 key chính có tự hồi phục):

Thứ tự ưu tiên: key riêng người dùng → Key chính 1 → Key chính 2 → Key chung hiện tại → Key dự phòng.
- Khi một key hết lượt (429): đánh dấu tạm nghỉ (cooldown tăng dần 60s → 5p → 15p → 30p) và chuyển
  ngay sang key kế tiếp (không đập lại 429 liên tục).
- Khi hết thời gian tạm nghỉ: tự động thử lại 2 key chính trước; nếu đã hồi quota (thành công) thì
  xóa cooldown và tiếp tục ưu tiên dùng 2 key chính.
- Nếu mọi key đang sẵn sàng đều lỗi: thử lại 1 lượt các key đang tạm nghỉ (phòng trường hợp đã hồi sớm),
  hết cả mới báo `AiKeysUnavailableError` để giao diện hiện hộp thoại dán key riêng.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, TypeVar

import httpx
from google import genai

from app.core.build_secrets import embedded_keys, embedded_primary_keys
from app.services import secret_store

logger = logging.getLogger(__name__)

T = TypeVar("T")
ClientFactory = Callable[[str], Any]
Clock = Callable[[], float]

QUOTA_CODES = frozenset({429})
INVALID_CODES = frozenset({400, 401, 403})
# Thời gian tạm nghỉ khi bị 429: 1 phút (hồi giới hạn theo phút) → 5 phút → 15 phút → tối đa 30 phút
COOLDOWN_STEPS_SECONDS: tuple[float, ...] = (60.0, 300.0, 900.0, 1800.0)


class KeySlot(StrEnum):
    USER = "USER"            # key người dùng dán (kho bảo mật Windows)
    PRIMARY_1 = "PRIMARY_1"  # key chính 1 (GitHub Secret GEMINI_PRIMARY_KEY_1 / .env)
    PRIMARY_2 = "PRIMARY_2"  # key chính 2 (GitHub Secret GEMINI_PRIMARY_KEY_2 / .env)
    SHARED = "SHARED"        # key chung hiện tại (GitHub Secret GEMINI_SHARED_KEY / GEMINI_API_KEY)
    BACKUP = "BACKUP"        # key dự phòng (GitHub Secret GEMINI_BACKUP_KEY)


class KeyState(StrEnum):
    MISSING = "MISSING"
    EXHAUSTED = "EXHAUSTED"
    INVALID = "INVALID"
    OK = "OK"


@dataclass(frozen=True, slots=True)
class KeyAttempt:
    slot: KeySlot
    state: KeyState


@dataclass(slots=True)
class _CooldownEntry:
    until: float
    strikes: int = 1


class KeyCooldownTracker:
    """Theo dõi key nào vừa bị 429 để tạm tránh trong lúc chờ hồi quota, hết giờ tự quay lại dùng."""

    def __init__(self) -> None:
        self._entries: dict[str, _CooldownEntry] = {}

    def is_cooling(self, key: str, now: float) -> bool:
        entry = self._entries.get(key)
        return entry is not None and now < entry.until

    def mark_exhausted(self, key: str, now: float) -> float:
        prev = self._entries.get(key)
        strikes = (prev.strikes + 1) if prev is not None else 1
        wait = COOLDOWN_STEPS_SECONDS[min(strikes - 1, len(COOLDOWN_STEPS_SECONDS) - 1)]
        self._entries[key] = _CooldownEntry(until=now + wait, strikes=strikes)
        return wait

    def mark_success(self, key: str) -> None:
        self._entries.pop(key, None)

    def clear(self) -> None:
        self._entries.clear()


_default_cooldown = KeyCooldownTracker()


def reset_cooldowns() -> None:
    """Xóa bộ nhớ tạm nghỉ của mọi key (dùng cho test hoặc khi đổi cấu hình)."""
    _default_cooldown.clear()


class AiKeysUnavailableError(RuntimeError):
    """Không key nào dùng được (chưa có / hết lượt / không hợp lệ)."""

    def __init__(self, attempts: list[KeyAttempt]) -> None:
        self.attempts = attempts
        has_any = any(a.state != KeyState.MISSING for a in attempts)
        super().__init__(
            "Hết lượt AI — dán API key Gemini của bạn để tiếp tục."
            if has_any
            else "Chưa có API key Gemini — dán key của bạn để tiếp tục."
        )


class AiUnreachableError(RuntimeError):
    """Không kết nối được Gemini (mất mạng / bị chặn) — đổi key không giúp được."""


def _clean(value: str | None) -> str | None:
    cleaned = (value or "").strip()
    return cleaned or None


def candidate_keys() -> list[tuple[KeySlot, str | None]]:
    from app.core.config import get_settings

    app_settings = get_settings()
    primary_1, primary_2 = embedded_primary_keys()
    shared, backup = embedded_keys()
    return [
        (KeySlot.USER, secret_store.get_gemini_api_key()),
        (KeySlot.PRIMARY_1, primary_1 or _clean(app_settings.GEMINI_PRIMARY_KEY_1)),
        (KeySlot.PRIMARY_2, primary_2 or _clean(app_settings.GEMINI_PRIMARY_KEY_2)),
        (KeySlot.SHARED, shared or _clean(app_settings.GEMINI_API_KEY)),
        (KeySlot.BACKUP, backup or _clean(app_settings.GEMINI_BACKUP_KEY)),
    ]


def _error_code(exc: BaseException) -> int | None:
    code = getattr(exc, "code", None)
    return code if isinstance(code, int) else None


def _is_network(exc: BaseException) -> bool:
    return isinstance(exc, (httpx.TransportError, ConnectionError, TimeoutError, OSError))


async def run_with_keys(
    call: Callable[[Any], Awaitable[T]],
    *,
    keys: list[tuple[KeySlot, str | None]] | None = None,
    client_factory: ClientFactory | None = None,
    cooldown: KeyCooldownTracker | None = None,
    clock: Clock = time.monotonic,
) -> T:
    """Chạy `call(client)` theo đúng thứ tự ưu tiên; key 429 tạm nghỉ rồi tự thử lại khi hết giờ chờ."""
    factory = client_factory or (lambda key: genai.Client(api_key=key))
    tracker = cooldown if cooldown is not None else _default_cooldown
    now = clock()
    raw_keys = keys if keys is not None else candidate_keys()

    # Tách key sẵn sàng và key đang tạm nghỉ (vẫn giữ đúng thứ tự ưu tiên trong từng nhóm)
    active: list[tuple[KeySlot, str]] = []
    cooling: list[tuple[KeySlot, str]] = []
    states: dict[KeySlot, KeyState] = {}
    slot_order: list[KeySlot] = []
    seen: set[str] = set()

    for slot, key in raw_keys:
        slot_order.append(slot)
        if not key or key in seen:
            states[slot] = KeyState.MISSING
            continue
        seen.add(key)
        if tracker.is_cooling(key, now):
            cooling.append((slot, key))
        else:
            active.append((slot, key))

    # Thử toàn bộ key sẵn sàng trước; nếu tất cả đều hỏng mới thử lại key đang tạm nghỉ (phòng đã hồi sớm)
    for slot, key in (*active, *cooling):
        try:
            result = await call(factory(key))
            tracker.mark_success(key)
            return result
        except Exception as exc:  # APIError của google-genai hoặc lỗi đã dịch có thuộc tính `code`
            code = _error_code(exc)
            if code in QUOTA_CODES:
                wait = tracker.mark_exhausted(key, clock())
                logger.warning("Key Gemini %s hết lượt, tạm nghỉ %.0fs rồi tự thử hồi lại; chuyển key kế tiếp", slot.value, wait)
                states[slot] = KeyState.EXHAUSTED
                continue
            if code in INVALID_CODES:
                logger.warning("Key Gemini %s không hợp lệ (%s), chuyển key sau", slot.value, code)
                states[slot] = KeyState.INVALID
                continue
            if code is None and _is_network(exc):
                raise AiUnreachableError("Không kết nối được Gemini. Kiểm tra mạng rồi thử lại.") from exc
            raise

    attempts = [KeyAttempt(slot, states.get(slot, KeyState.MISSING)) for slot in slot_order]
    raise AiKeysUnavailableError(attempts)
