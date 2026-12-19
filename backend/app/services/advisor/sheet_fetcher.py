"""Tải dữ liệu CSV từ link Google Sheets công khai (chống SSRF, giới hạn dung lượng, báo lỗi dễ hiểu)."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

import httpx

ALLOWED_SHEET_HOSTS: frozenset[str] = frozenset({"docs.google.com"})
LOGIN_HOSTS: frozenset[str] = frozenset({"accounts.google.com"})
SHEET_ID_PATTERN = re.compile(r"^/spreadsheets/d/([A-Za-z0-9_-]{10,120})(?:/|$)")
PUBLISHED_SHEET_PATTERN = re.compile(r"^/spreadsheets/d/e/([A-Za-z0-9_-]{10,160})/pub")
GID_PATTERN = re.compile(r"gid=(\d+)")

MAX_SHEET_BYTES = 15 * 1024 * 1024  # 15 MB
DEFAULT_SHEET_TIMEOUT = 25.0
SHEET_HEADERS = {
    "Accept": "text/csv,text/plain;q=0.9,*/*;q=0.8",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
}


class InvalidSheetUrlError(ValueError):
    pass


class SheetFetchError(RuntimeError):
    pass


class SheetPrivateError(SheetFetchError):
    """Google Sheet đang ở chế độ Riêng tư / cần đăng nhập."""


def _extract_gid(query: str, fragment: str) -> str | None:
    params = parse_qs(query)
    raw = params.get("gid", [None])[0]
    if raw and raw.isdigit():
        return raw
    match = GID_PATTERN.search(fragment or "")
    return match.group(1) if match else None


def build_sheet_export_url(url: str) -> str:
    """Kiểm tra link Google Sheets (chặn SSRF) và dựng URL xuất CSV chuẩn."""
    raw = (url or "").strip()
    if not raw:
        raise InvalidSheetUrlError("Link Google Sheet không được để trống.")
    if not re.match(r"^https?://", raw, re.IGNORECASE):
        raw = "https://" + raw

    parts = urlsplit(raw)
    host = (parts.hostname or "").lower()
    if host not in ALLOWED_SHEET_HOSTS:
        raise InvalidSheetUrlError("Chỉ hỗ trợ link Google Sheets (docs.google.com/spreadsheets/...).")

    gid = _extract_gid(parts.query, parts.fragment)

    pub_match = PUBLISHED_SHEET_PATTERN.match(parts.path)
    if pub_match:
        export = f"https://docs.google.com/spreadsheets/d/e/{pub_match.group(1)}/pub?output=csv"
        return f"{export}&gid={gid}&single=true" if gid else export

    sheet_match = SHEET_ID_PATTERN.match(parts.path)
    if not sheet_match:
        raise InvalidSheetUrlError(
            "Link không đúng định dạng Google Sheets. Hãy sao chép đường dẫn dạng docs.google.com/spreadsheets/d/..."
        )
    export = f"https://docs.google.com/spreadsheets/d/{sheet_match.group(1)}/export?format=csv"
    return f"{export}&gid={gid}" if gid else export


PRIVATE_MESSAGE = (
    "Không mở được Google Sheet này vì đang ở chế độ riêng tư. "
    "Bạn chọn 1 trong 2 cách: (1) Trong Google Sheets bấm Chia sẻ → “Bất kỳ ai có đường liên kết (Người xem)” "
    "rồi thử lại; hoặc (2) Tải file Excel (.xlsx) / CSV từ Google Sheets rồi chọn file trên máy."
)


def _check_response_headers(response: httpx.Response) -> None:
    final_host = (urlsplit(str(response.url)).hostname or "").lower()
    final_path = urlsplit(str(response.url)).path
    if final_host in LOGIN_HOSTS or "ServiceLogin" in final_path:
        raise SheetPrivateError(PRIVATE_MESSAGE)
    if response.status_code in (401, 403):
        raise SheetPrivateError(PRIVATE_MESSAGE)
    if response.status_code == 404:
        raise SheetFetchError("Không tìm thấy Google Sheet (404). Hãy kiểm tra lại link hoặc mã tab (gid).")
    if response.status_code >= 400:
        raise SheetFetchError(f"Google Sheets trả về mã lỗi HTTP {response.status_code}.")


async def fetch_sheet_csv(
    url: str,
    *,
    client: httpx.AsyncClient | None = None,
    timeout: float = DEFAULT_SHEET_TIMEOUT,
) -> tuple[bytes, str]:
    """Tải nội dung CSV của một Google Sheet công khai. Trả về (bytes, filename)."""
    export_url = build_sheet_export_url(url)
    owns_client = client is None
    http_client = client or httpx.AsyncClient(
        follow_redirects=True, timeout=httpx.Timeout(timeout), headers=SHEET_HEADERS
    )
    try:
        async with http_client.stream("GET", export_url, headers=SHEET_HEADERS, follow_redirects=True) as response:
            _check_response_headers(response)
            content_type = (response.headers.get("content-type") or "").lower()
            chunks: list[bytes] = []
            total = 0
            async for chunk in response.aiter_bytes():
                total += len(chunk)
                if total > MAX_SHEET_BYTES:
                    raise SheetFetchError("Google Sheet quá lớn (tối đa 15 MB). Hãy tải file về máy và lọc bớt dòng.")
                chunks.append(chunk)
            content = b"".join(chunks)
            if "text/html" in content_type or content.lstrip()[:15].lower().startswith(b"<!doctype html"):
                preview = content[:2000].decode("utf-8", errors="ignore").lower()
                if any(token in preview for token in ("servicelogin", "accounts.google.com", "request access", "yêu cầu quyền")):
                    raise SheetPrivateError(PRIVATE_MESSAGE)
                raise SheetFetchError("Google Sheets không trả về dữ liệu bảng. Hãy kiểm tra lại link hoặc tải file Excel/CSV.")
            return content, "google_sheet.csv"
    except (InvalidSheetUrlError, SheetFetchError):
        raise
    except httpx.TimeoutException as exc:
        raise SheetFetchError("Hết thời gian chờ khi tải Google Sheet.") from exc
    except httpx.HTTPError as exc:
        raise SheetFetchError(f"Không thể tải Google Sheet: {exc}") from exc
    finally:
        if owns_client:
            await http_client.aclose()
