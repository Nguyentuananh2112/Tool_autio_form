"""Sinh địa chỉ email tiếng Việt tự nhiên cho form bật 'Thu thập email — Người trả lời nhập' (RISK-003)."""

from __future__ import annotations

import re

import numpy as np

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_SURNAMES = (
    "nguyen", "tran", "le", "pham", "hoang", "huynh", "phan", "vu", "vo", "dang",
    "bui", "do", "ho", "ngo", "duong", "ly", "dinh", "truong", "mai", "trinh",
)
_MIDDLES = (
    "minh", "anh", "gia", "thanh", "hoang", "thao", "ngoc", "khanh", "quoc", "duc",
    "tu", "phuong", "bao", "gia", "nhat", "tuan", "hai", "thu", "hong", "my",
)
_GIVENS = (
    "anh", "linh", "trang", "huy", "nam", "khanh", "vy", "nhi", "long", "khoa",
    "hang", "thu", "thao", "dat", "duy", "quan", "nhung", "huong", "my", "trinh",
    "hieu", "phong", "dung", "tuan", "quynh", "ngan", "tien", "son", "lan", "chau",
)
DEFAULT_DOMAINS = ("gmail.com",)


def is_valid_email(value: str) -> bool:
    return bool(EMAIL_REGEX.match(value.strip()))


def clean_domains(domains: list[str] | None) -> list[str]:
    cleaned: list[str] = []
    for raw in domains or []:
        dom = raw.strip().lstrip("@").lower()
        if dom and "." in dom and " " not in dom and dom not in cleaned:
            cleaned.append(dom)
    return cleaned or list(DEFAULT_DOMAINS)


def clean_custom_emails(pool: list[str] | None) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for raw in pool or []:
        email = raw.strip()
        key = email.casefold()
        if email and is_valid_email(email) and key not in seen:
            seen.add(key)
            result.append(email)
    return result


def generate_emails(
    count: int,
    rng: np.random.Generator,
    *,
    domains: list[str] | None = None,
    custom_pool: list[str] | None = None,
) -> list[str]:
    """Sinh `count` email hợp lệ, ưu tiên không trùng nhau trong cùng chiến dịch."""
    if count <= 0:
        return []
    custom = clean_custom_emails(custom_pool)
    if custom:
        order = rng.permutation(len(custom)).tolist()
        shuffled = [custom[i] for i in order]
        return [shuffled[i % len(shuffled)] for i in range(count)]

    domain_list = clean_domains(domains)
    used: set[str] = set()
    emails: list[str] = []
    for idx in range(count):
        email = ""
        for _ in range(30):
            surname = _SURNAMES[int(rng.integers(0, len(_SURNAMES)))]
            middle = _MIDDLES[int(rng.integers(0, len(_MIDDLES)))]
            given = _GIVENS[int(rng.integers(0, len(_GIVENS)))]
            year = int(rng.integers(1996, 2008))
            pattern = int(rng.integers(0, 4))
            if pattern == 0:
                local = f"{given}.{surname}{year % 100:02d}"
            elif pattern == 1:
                local = f"{middle}{given}{year}"
            elif pattern == 2:
                local = f"{surname}{given}{int(rng.integers(10, 999))}"
            else:
                local = f"{given}{middle}_{year % 100:02d}"
            domain = domain_list[int(rng.integers(0, len(domain_list)))]
            candidate = f"{local}@{domain}"
            if candidate not in used:
                email = candidate
                break
        if not email:
            domain = domain_list[idx % len(domain_list)]
            email = f"user{idx + 1}_{int(rng.integers(1000, 9999))}@{domain}"
        used.add(email)
        emails.append(email)
    return emails
