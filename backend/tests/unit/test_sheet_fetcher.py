"""Unit test cho sheet_fetcher: chống SSRF, trích gid, bắt lỗi Sheet riêng tư & quá dung lượng."""

from __future__ import annotations

import httpx
import pytest

from app.services.advisor.sheet_fetcher import (
    MAX_SHEET_BYTES,
    InvalidSheetUrlError,
    SheetFetchError,
    SheetPrivateError,
    build_sheet_export_url,
    fetch_sheet_csv,
)


def test_build_export_url_tu_link_edit_co_gid_query_va_fragment() -> None:
    u1 = "https://docs.google.com/spreadsheets/d/1FakeSheetIdOnlyForUnitTests0000000000000001/edit?resourcekey=&gid=12345678#gid=12345678"
    assert build_sheet_export_url(u1) == (
        "https://docs.google.com/spreadsheets/d/1FakeSheetIdOnlyForUnitTests0000000000000001/export?format=csv&gid=12345678"
    )
    u2 = "docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit#gid=999"
    assert build_sheet_export_url(u2) == (
        "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/export?format=csv&gid=999"
    )
    u3 = "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit?usp=sharing"
    assert build_sheet_export_url(u3) == (
        "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/export?format=csv"
    )


def test_build_export_url_link_publish() -> None:
    u = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSomeLongPublishedId12345/pubhtml?gid=12"
    assert build_sheet_export_url(u) == (
        "https://docs.google.com/spreadsheets/d/e/2PACX-1vSomeLongPublishedId12345/pub?output=csv&gid=12&single=true"
    )


@pytest.mark.parametrize("bad_url", [
    "",
    "https://evil.example.com/spreadsheets/d/1234567890123/edit",
    "http://127.0.0.1:8765/api/v1/health",
    "https://docs.google.com/forms/d/1234567890123/viewform",
    "https://docs.google.com/spreadsheets/d/short/edit",
])
def test_chan_ssrf_va_link_khong_hop_le(bad_url: str) -> None:
    with pytest.raises(InvalidSheetUrlError):
        build_sheet_export_url(bad_url)


async def test_sheet_rieng_tu_403_hoac_chuyen_huong_dang_nhap() -> None:
    def handler_403(_: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="Forbidden")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler_403)) as client:
        with pytest.raises(SheetPrivateError, match="chế độ riêng tư"):
            await fetch_sheet_csv("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit", client=client)

    def handler_login(request: httpx.Request) -> httpx.Response:
        if "accounts.google.com" not in str(request.url):
            return httpx.Response(302, headers={"Location": "https://accounts.google.com/ServiceLogin?continue=..."})
        return httpx.Response(200, text="<html>Sign in</html>", headers={"Content-Type": "text/html"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler_login), follow_redirects=True) as client:
        with pytest.raises(SheetPrivateError):
            await fetch_sheet_csv("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit", client=client)


async def test_sheet_qua_15mb_bi_chan() -> None:
    big_chunk = b"a" * (MAX_SHEET_BYTES + 1024)

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=big_chunk, headers={"Content-Type": "text/csv; charset=utf-8"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(SheetFetchError, match="quá lớn"):
            await fetch_sheet_csv("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit", client=client)


async def test_tai_sheet_csv_thanh_cong() -> None:
    csv_bytes = "A,B\n1,2\n".encode("utf-8")

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=csv_bytes, headers={"Content-Type": "text/csv; charset=utf-8"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        content, filename = await fetch_sheet_csv(
            "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit", client=client
        )
    assert content == csv_bytes and filename == "google_sheet.csv"
