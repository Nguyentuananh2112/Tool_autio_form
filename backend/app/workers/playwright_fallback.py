"""Trình duyệt dự phòng (Mục 5.4.C bước 3) cho form có kiểm tra dữ liệu phức tạp (lỗi 400).

Cách làm: mở link điền sẵn (`viewform?usp=pp_url&entry.X=...`) rồi chỉ bấm "Tiếp"/"Gửi" —
Google tự đi đúng nhánh, không cần tìm và click từng ô. KHÔNG dùng để lách lỗi 429/403
(dev-notes SPEC-012). Chromium được tải riêng khi người dùng bật tính năng (RISK-006).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import urlencode

from app.models.submission_log import EngineUsed
from app.schemas.form_schema import ParsedFormStructure
from app.services.spss_generator import ANSWER_KIND_DATE, ANSWER_KIND_TIME, GeneratedResponse
from app.workers.form_page import (
    FormButton,
    fill_ratings,
    find_button,
    is_confirmation,
    page_history,
    wait_until_rendered,
)
from app.workers.submission_types import OutcomeKind, SubmitOutcome

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_MS = 30_000
NAV_START_TIMEOUT_S = 1.5  # JS trên trình duyệt phát POST chuyển trang trong < 200ms nếu không bị chặn lỗi nhập
POST_LOAD_SETTLE_MS = 200  # Cho Google Wiz gắn listener nút/cảnh báo sau sự kiện load
NO_NAV_SETTLE_MS = 300     # Chờ ngắn khi không chuyển trang để đọc [role="alert"] nếu có


class FallbackUnavailableError(RuntimeError):
    pass


def build_prefill_url(structure: ParsedFormStructure, response: GeneratedResponse) -> str:
    pairs: list[tuple[str, str]] = [("usp", "pp_url")]
    if response.email:
        pairs.append(("emailAddress", response.email))
    for entry_id, answer in response.answers.items():
        key = f"entry.{entry_id}"
        if answer.kind in (ANSWER_KIND_DATE, ANSWER_KIND_TIME):
            pairs.append((key, answer.values[0]))
            continue
        pairs.extend((key, value) for value in answer.values)
        if answer.other_text is not None:
            pairs.append((f"{key}.other_option_response", answer.other_text))
    return f"{structure.view_url}?{urlencode(pairs)}"


class PlaywrightSubmitter:
    def __init__(self, *, headless: bool = True, timeout_ms: int = DEFAULT_TIMEOUT_MS, proxy: str | None = None) -> None:
        self._headless = headless
        self._timeout_ms = timeout_ms
        self._proxy = proxy
        self._playwright: Any = None
        self._browser: Any = None

    async def start(self) -> None:
        if self._browser is not None:
            return
        try:
            from playwright.async_api import Error as PlaywrightError
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise FallbackUnavailableError("Chưa cài thư viện Playwright.") from exc
        try:
            self._playwright = await async_playwright().start()
            launch_args: dict[str, Any] = {"headless": self._headless}
            if self._proxy:
                launch_args["proxy"] = {"server": self._proxy}
            self._browser = await self._playwright.chromium.launch(**launch_args)
        except PlaywrightError as exc:
            await self.close()
            raise FallbackUnavailableError(
                "Chưa tải trình duyệt dự phòng. Vào Cài đặt → Trình duyệt dự phòng → Tải trình duyệt."
            ) from exc

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
            self._browser = None
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None

    async def submit(self, structure: ParsedFormStructure, response: GeneratedResponse) -> SubmitOutcome:
        await self.start()
        from playwright.async_api import Error as PlaywrightError
        from playwright.async_api import TimeoutError as PlaywrightTimeoutError

        context = await self._browser.new_context(locale="vi-VN")
        page = await context.new_page()
        page.set_default_timeout(self._timeout_ms)
        try:
            initial = await page.goto(build_prefill_url(structure, response), wait_until="load")
            if outcome := self._http_error_outcome(initial.status if initial else None):
                return outcome
            for _ in range(structure.total_pages + 2):
                if await is_confirmation(page):
                    return SubmitOutcome(OutcomeKind.SUCCESS, 200, EngineUsed.PLAYWRIGHT)
                await wait_until_rendered(page)
                await fill_ratings(page, structure, response)
                submit_button = await find_button(page, FormButton.SUBMIT)
                if submit_button is not None:
                    nav_status = await self._click_and_wait(page, submit_button)
                    if outcome := self._http_error_outcome(nav_status):
                        return outcome
                    if (nav_status is None or nav_status < 400) and await is_confirmation(page):
                        return SubmitOutcome(OutcomeKind.SUCCESS, 200, EngineUsed.PLAYWRIGHT)
                    error = await self._visible_error(page)
                    return SubmitOutcome(
                        OutcomeKind.VALIDATION, nav_status or 400, EngineUsed.PLAYWRIGHT,
                        error=error or "Bấm Gửi nhưng Google không xác nhận đã nhận câu trả lời.",
                    )
                next_button = await find_button(page, FormButton.NEXT)
                if next_button is None:
                    break
                before = await page_history(page)
                nav_status = await self._click_and_wait(page, next_button)
                if outcome := self._http_error_outcome(nav_status):
                    return outcome
                if await page_history(page) == before and not (
                    (nav_status is None or nav_status < 400) and await is_confirmation(page)
                ):
                    error = await self._visible_error(page)
                    return SubmitOutcome(
                        OutcomeKind.VALIDATION, nav_status or 400, EngineUsed.PLAYWRIGHT,
                        error=error or "Bấm Tiếp nhưng form không sang trang sau.",
                    )
            error = await self._visible_error(page)
            return SubmitOutcome(
                OutcomeKind.VALIDATION, 400, EngineUsed.PLAYWRIGHT,
                error=error or "Không tìm thấy nút Tiếp/Gửi trên trang form.",
            )
        except PlaywrightTimeoutError:
            error = await self._visible_error(page)
            return SubmitOutcome(
                OutcomeKind.VALIDATION if error else OutcomeKind.NETWORK, 0, EngineUsed.PLAYWRIGHT,
                error=error or "Trình duyệt chờ trang form quá lâu.",
            )
        except PlaywrightError as exc:
            return SubmitOutcome(OutcomeKind.NETWORK, 0, EngineUsed.PLAYWRIGHT, error=f"Lỗi trình duyệt: {exc}")
        finally:
            await context.close()

    async def _click_and_wait(self, page: Any, button: Any) -> int | None:
        """Bấm nút Tiếp/Gửi và chờ chuyển trang hoàn tất thực sự (BUG-023).

        Google Forms chuyển trang bằng HTTP POST tới /formResponse. Đợi cố định 500ms sẽ rơi đúng
        lúc trang mới đang tải dở (URL đã đổi, DOM rỗng → không thấy fbzx → báo thành công giả).
        Phát hiện xem cú bấm có kích hoạt navigation request không:
        - Không phát request (VD: Google chặn ngay bằng lỗi bắt buộc) → về nhanh sau ~1.5s.
        - Có phát request → chờ tới khi main frame commit trang mới và đạt trạng thái `load`.
        """
        from playwright.async_api import Error as PlaywrightError
        from playwright.async_api import TimeoutError as PlaywrightTimeoutError

        nav_started = asyncio.Event()
        nav_done = asyncio.Event()
        nav_committed = False
        nav_status: int | None = None
        nav_failure: str | None = None
        main_frame = page.main_frame

        def _on_request(request: Any) -> None:
            if request.is_navigation_request() and request.frame == main_frame:
                nav_started.set()

        def _on_response(response: Any) -> None:
            nonlocal nav_status
            if response.request.is_navigation_request() and response.request.frame == main_frame:
                nav_status = response.status

        def _on_navigated(frame: Any) -> None:
            nonlocal nav_committed
            if frame == main_frame:
                nav_committed = True
                nav_started.set()
                nav_done.set()

        def _on_failed(request: Any) -> None:
            nonlocal nav_failure
            if request.is_navigation_request() and request.frame == main_frame and not nav_committed:
                nav_failure = request.failure or "Yêu cầu chuyển trang bị ngắt"
                nav_done.set()

        page.on("request", _on_request)
        page.on("response", _on_response)
        page.on("framenavigated", _on_navigated)
        page.on("requestfailed", _on_failed)
        try:
            await button.click()
            try:
                await asyncio.wait_for(nav_started.wait(), timeout=NAV_START_TIMEOUT_S)
            except TimeoutError:
                await page.wait_for_timeout(NO_NAV_SETTLE_MS)
                return None

            try:
                await asyncio.wait_for(nav_done.wait(), timeout=self._timeout_ms / 1000)
            except TimeoutError as exc:
                raise PlaywrightTimeoutError("Quá thời gian chờ Google tải trang tiếp theo.") from exc

            if not nav_committed and nav_failure:
                raise PlaywrightError(nav_failure)

            await page.wait_for_load_state("load", timeout=self._timeout_ms)
            await page.wait_for_timeout(POST_LOAD_SETTLE_MS)
            return nav_status
        finally:
            page.remove_listener("request", _on_request)
            page.remove_listener("response", _on_response)
            page.remove_listener("framenavigated", _on_navigated)
            page.remove_listener("requestfailed", _on_failed)

    @staticmethod
    def _http_error_outcome(status: int | None) -> SubmitOutcome | None:
        if status is None or status < 400:
            return None
        if status in (429, 403):
            return SubmitOutcome(
                OutcomeKind.BLOCKED, status, EngineUsed.PLAYWRIGHT,
                error=f"Google tạm chặn phản hồi (HTTP {status}).",
            )
        if status == 404:
            return SubmitOutcome(
                OutcomeKind.FATAL, status, EngineUsed.PLAYWRIGHT,
                error="Không tìm thấy biểu mẫu (HTTP 404).",
            )
        if status >= 500:
            return SubmitOutcome(
                OutcomeKind.SERVER, status, EngineUsed.PLAYWRIGHT,
                error=f"Máy chủ Google lỗi tạm thời (HTTP {status}).",
            )
        return None

    @staticmethod
    async def _visible_error(page: Any) -> str | None:
        alerts = page.locator('[role="alert"]')
        try:
            for index in range(await alerts.count()):
                text = (await alerts.nth(index).inner_text()).strip()
                if text:
                    return text
        except Exception:  # noqa: BLE001 — chỉ để lấy thông báo, không được làm hỏng luồng chính
            logger.debug("Không đọc được thông báo lỗi trên trang", exc_info=True)
        return None
