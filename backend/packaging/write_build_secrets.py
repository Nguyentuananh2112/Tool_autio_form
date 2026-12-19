"""Sinh app/core/_build_secrets.py từ biến môi trường (GitHub Secrets) trước khi đóng gói.

Dùng trong .github/workflows/release.yml:
    GEMINI_PRIMARY_KEY_1=${{ secrets.GEMINI_PRIMARY_KEY_1 }}
    GEMINI_PRIMARY_KEY_2=${{ secrets.GEMINI_PRIMARY_KEY_2 }}
    GEMINI_SHARED_KEY=${{ secrets.GEMINI_SHARED_KEY }}
    GEMINI_BACKUP_KEY=${{ secrets.GEMINI_BACKUP_KEY }}
    python packaging/write_build_secrets.py
Không in key ra log. Thiếu biến nào thì key đó để trống (app sẽ chuyển key kế hoặc hỏi người dùng dán key riêng).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.build_secrets import encode  # noqa: E402

TARGET = BACKEND_DIR / "app" / "core" / "_build_secrets.py"


def main() -> None:
    primary_1 = os.environ.get("GEMINI_PRIMARY_KEY_1", "").strip()
    primary_2 = os.environ.get("GEMINI_PRIMARY_KEY_2", "").strip()
    shared = os.environ.get("GEMINI_SHARED_KEY", "").strip()
    backup = os.environ.get("GEMINI_BACKUP_KEY", "").strip()
    TARGET.write_text(
        "# File sinh tự động lúc build — KHÔNG commit (đã gitignore).\n"
        f"PRIMARY_1 = {encode(primary_1) if primary_1 else ''!r}\n"
        f"PRIMARY_2 = {encode(primary_2) if primary_2 else ''!r}\n"
        f"SHARED = {encode(shared) if shared else ''!r}\n"
        f"BACKUP = {encode(backup) if backup else ''!r}\n",
        encoding="utf-8",
    )
    print(
        f"Đã ghi {TARGET.name}: "
        f"key chính 1={'có' if primary_1 else 'không'}, "
        f"key chính 2={'có' if primary_2 else 'không'}, "
        f"key chung={'có' if shared else 'không'}, "
        f"key dự phòng={'có' if backup else 'không'}"
    )


if __name__ == "__main__":
    main()
