"""Giải mã mảng quy tắc kiểm tra dữ liệu (validation — meta[4]) của Google Form (Đợt 2 #2).

Chỉ xử lý 4 nhóm phổ biến nhất (~95% form thực tế): Checkbox min/max, Số, Độ dài văn bản, Email/URL;
Regex tùy biến chỉ ghi nhận để cảnh báo trên giao diện, không cố giải ngược.
"""

from __future__ import annotations

from typing import Any

from app.schemas.form_schema import QuestionValidation, ValidationKind


def _as_float(value: Any) -> float | None:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def _as_int(value: Any) -> int | None:
    num = _as_float(value)
    return int(round(num)) if num is not None else None


def parse_question_validation(raw_rules: Any) -> QuestionValidation | None:
    """Chuyển `meta[4]` trong FB_PUBLIC_LOAD_DATA_ thành QuestionValidation (trả None nếu không có / không hiểu)."""
    if not isinstance(raw_rules, list) or not raw_rules:
        return None
    rule = raw_rules[0]
    if not isinstance(rule, list) or len(rule) < 2:
        return None
    rule_type = _as_int(rule[0])
    operator = _as_int(rule[1])
    args = rule[2] if len(rule) > 2 and isinstance(rule[2], list) else []
    custom_error = str(rule[3]).strip() if len(rule) > 3 and rule[3] else None

    if rule_type == 7:  # Checkbox count
        n = _as_int(args[0]) if args else None
        if n is None or n < 1:
            return None
        if operator == 200:  # Select at least
            return QuestionValidation(kind=ValidationKind.CHECKBOX, min_checked=n, custom_error=custom_error)
        if operator == 201:  # Select at most
            return QuestionValidation(kind=ValidationKind.CHECKBOX, max_checked=n, custom_error=custom_error)
        if operator == 204:  # Select exactly
            return QuestionValidation(kind=ValidationKind.CHECKBOX, min_checked=n, max_checked=n, custom_error=custom_error)
        return None

    if rule_type == 1:  # Number
        a = _as_float(args[0]) if len(args) > 0 else None
        b = _as_float(args[1]) if len(args) > 1 else None
        if operator == 1 and a is not None:  # >
            return QuestionValidation(kind=ValidationKind.NUMBER, min_value=a + 1.0, custom_error=custom_error)
        if operator == 2 and a is not None:  # >=
            return QuestionValidation(kind=ValidationKind.NUMBER, min_value=a, custom_error=custom_error)
        if operator == 3 and a is not None:  # <
            return QuestionValidation(kind=ValidationKind.NUMBER, max_value=a - 1.0, custom_error=custom_error)
        if operator == 4 and a is not None:  # <=
            return QuestionValidation(kind=ValidationKind.NUMBER, max_value=a, custom_error=custom_error)
        if operator == 5 and a is not None:  # ==
            return QuestionValidation(kind=ValidationKind.NUMBER, min_value=a, max_value=a, custom_error=custom_error)
        if operator == 7 and a is not None and b is not None:  # between
            lo, hi = (a, b) if a <= b else (b, a)
            return QuestionValidation(kind=ValidationKind.NUMBER, min_value=lo, max_value=hi, custom_error=custom_error)
        if operator in (9, 10):  # is number / whole number
            return QuestionValidation(kind=ValidationKind.NUMBER, integer_only=(operator == 10), custom_error=custom_error)
        return QuestionValidation(kind=ValidationKind.NUMBER, custom_error=custom_error)

    if rule_type == 6:  # Length
        n = _as_int(args[0]) if args else None
        if n is None or n < 1:
            return None
        if operator == 202:  # Max character count
            return QuestionValidation(kind=ValidationKind.LENGTH, max_length=n, custom_error=custom_error)
        if operator == 203:  # Min character count
            return QuestionValidation(kind=ValidationKind.LENGTH, min_length=n, custom_error=custom_error)
        return None

    if rule_type == 2:  # Text
        if operator == 102:
            return QuestionValidation(kind=ValidationKind.EMAIL, custom_error=custom_error)
        if operator == 103:
            return QuestionValidation(kind=ValidationKind.URL, custom_error=custom_error)
        return None

    if rule_type == 4:  # Regex
        return QuestionValidation(kind=ValidationKind.REGEX, custom_error=custom_error)

    return None
