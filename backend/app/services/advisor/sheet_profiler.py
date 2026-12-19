"""Phân tích bảng câu trả lời (Google Sheet / Excel / CSV) để trích thống kê phục vụ gợi ý cấu hình."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.schemas.advisor_schema import QuestionKind
from app.schemas.form_schema import ParsedFormStructure, ParsedQuestion, QuestionType
from app.services.answer_coercion import CoercionError, coerce_cell, normalize
from app.services.excel_mapper import build_records, suggest_mappings
from app.services.spss.answers import Answer
from app.services.spss.page_navigator import PageNavigator
from app.services.spss.scales import scale_values_for
from app.services.spss.statistics import cronbach_alpha, mean_inter_item_correlation

MAX_CHECKED_RE = re.compile(r"tối đa\s*(\d+)", re.IGNORECASE)
PII_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PII_PHONE_RE = re.compile(r"(?:\+?84|0)(?:[\s.\-]?\d){8,10}")
PII_URL_RE = re.compile(r"(?:https?://|www\.|fb\.com/|facebook\.com/|zalo\.me/)", re.IGNORECASE)

# Từ khóa nhận diện câu theo dõi nguồn / định danh cá nhân (bỏ dấu khi so khớp)
SENSITIVE_PATTERNS: tuple[tuple[str, str], ...] = (
    ("nhan form", "Câu theo dõi nguồn phát form — nên tự chọn tên / nhóm của bạn."),
    ("nhan khao sat", "Câu theo dõi nguồn phát khảo sát — nên tự chọn tên / nhóm của bạn."),
    ("tu ai", "Câu hỏi người giới thiệu / nguồn phát — tránh điền nhầm sang người khác."),
    ("nguoi gioi thieu", "Câu hỏi người giới thiệu — nên tự chọn giá trị phù hợp."),
    ("cong tac vien", "Câu theo dõi cộng tác viên — nên tự chọn giá trị cố định."),
    ("ma sinh vien", "Câu định danh (Mã sinh viên) — không nên tự sao chép từ người khác."),
    ("mssv", "Câu định danh (MSSV) — không nên tự sao chép từ người khác."),
    ("ho va ten", "Câu định danh (Họ và tên) — cần kiểm tra riêng."),
    ("ho ten", "Câu định danh (Họ tên) — cần kiểm tra riêng."),
    ("so dien thoai", "Câu thông tin liên hệ (SĐT) — cần kiểm tra riêng."),
    ("dia chi email", "Câu thông tin liên hệ (Email) — cần kiểm tra riêng."),
)

ORDINAL_OPTION_HINTS: tuple[str, ...] = (
    "rat dong y", "hoan toan", "dong y", "hai long", "thuong xuyen", "hiem khi", "khong bao gio",
    "luon luon", "thinh thoang", "rat tot", "rat kem", "binh thuong", "duoi ", "tren ", "tu ",
    "thang", "nam", "trieu", "tuoi", "muc do", "khong biet", "rat ro",
)

MIN_GRID_ROWS_FOR_SPSS = 3
MIN_GRID_ROWS_FOR_STRAIGHT_LINER = 6
MAX_REFERENCE_EXAMPLES = 20
MAX_OTHER_SAMPLES = 20


def detect_max_checked(question: ParsedQuestion) -> int | None:
    match = MAX_CHECKED_RE.search(question.title)
    return int(match.group(1)) if match else None


def detect_sensitive(question: ParsedQuestion) -> str | None:
    text = normalize(question.row_label or question.title, strip_accents=True)
    for keyword, reason in SENSITIVE_PATTERNS:
        if keyword in text:
            return reason
    return None


def detect_question_kind(question: ParsedQuestion) -> QuestionKind:
    if question.is_text:
        return QuestionKind.TEXT
    if question.type_id in (QuestionType.DATE, QuestionType.TIME):
        return QuestionKind.DATE_TIME
    if question.is_multi_select:
        return QuestionKind.MULTI_SELECT
    if question.type_id in (QuestionType.LINEAR_SCALE, QuestionType.RATING, QuestionType.GRID):
        return QuestionKind.ORDINAL
    options = question.choice_options
    if not options:
        return QuestionKind.CATEGORICAL
    # Dãy số nguyên liên tiếp (1..5, 1..10) → thứ bậc
    if all(re.fullmatch(r"-?\d+", o.value.strip()) for o in options):
        return QuestionKind.ORDINAL
    joined = " ".join(normalize(o.label, strip_accents=True) for o in options)
    hits = sum(1 for hint in ORDINAL_OPTION_HINTS if hint in joined)
    if hits >= 2:
        return QuestionKind.ORDINAL
    return QuestionKind.CATEGORICAL


def _contains_pii(text: str) -> bool:
    return bool(PII_EMAIL_RE.search(text) or PII_PHONE_RE.search(text) or PII_URL_RE.search(text))


def _sample_diverse_texts(raw_texts: list[str], limit: int = MAX_REFERENCE_EXAMPLES) -> list[str]:
    """Lọc PII, ưu tiên các ý xuất hiện nhiều nhất trong Sheet + bổ sung câu đa dạng độ dài."""
    by_norm: dict[str, Counter[str]] = {}
    for raw in raw_texts:
        text = " ".join(raw.split()).strip()
        if len(text) < 2 or len(text) > 300 or _contains_pii(text):
            continue
        by_norm.setdefault(normalize(text), Counter())[text] += 1

    if not by_norm:
        return []

    # (đại diện viết phổ biến nhất, tổng số lần xuất hiện)
    items = [(counter.most_common(1)[0][0], sum(counter.values())) for counter in by_norm.values()]
    if len(items) <= limit:
        items.sort(key=lambda pair: (-pair[1], len(pair[0])))
        return [text for text, _ in items]

    # Nửa đầu: ưu tiên top ý được nhắc lặp lại nhiều nhất (để AI biết trọng tâm dữ liệu thật)
    top_quota = min(8, limit // 2)
    frequent = sorted((p for p in items if p[1] >= 2), key=lambda p: (-p[1], -len(p[0])))[:top_quota]
    picked = [text for text, _ in frequent]
    picked_keys = {normalize(text) for text in picked}

    # Phần còn lại: lấy trải đều theo độ dài từ ngắn đến dài
    rest = [text for text, _ in items if normalize(text) not in picked_keys]
    remaining_slots = limit - len(picked)
    if rest and remaining_slots > 0:
        rest.sort(key=len)
        indices = np.linspace(0, len(rest) - 1, num=min(remaining_slots, len(rest)), dtype=int)
        picked.extend(rest[int(idx)] for idx in dict.fromkeys(indices))
    return picked[:limit]


def _top_other_samples(raw_others: list[str], limit: int = MAX_OTHER_SAMPLES) -> list[str]:
    """Gom các biến thể hoa/thường ('Giáo Viên' / 'giáo Viên'), giữ cách viết phổ biến nhất."""
    by_norm: dict[str, Counter[str]] = {}
    for raw in raw_others:
        text = " ".join(raw.split()).strip()
        if not text or _contains_pii(text):
            continue
        by_norm.setdefault(text.casefold(), Counter())[text] += 1
    ranked = sorted(by_norm.values(), key=lambda c: -sum(c.values()))
    return [counter.most_common(1)[0][0] for counter in ranked[:limit]]


@dataclass(slots=True)
class QuestionStats:
    entry_id: str
    matched_column: str | None = None
    n_effective: int = 0
    n_reached: int = 0
    counts: Counter[str] = field(default_factory=Counter)
    checked_lengths: list[int] = field(default_factory=list)
    other_samples: list[str] = field(default_factory=list)
    reference_examples: list[str] = field(default_factory=list)


@dataclass(slots=True)
class GridGroupStats:
    grid_item_id: int
    name: str
    entries: list[str]
    scale_lo: int
    scale_hi: int
    n_effective: int = 0
    mean: float | None = None
    std: float | None = None
    r_bar: float | None = None
    alpha: float | None = None


@dataclass(slots=True)
class SheetProfile:
    total_rows: int = 0
    valid_rows: int = 0
    invalid_rows: int = 0
    straight_liner_rows: int = 0
    matched_questions: int = 0
    zero_option_count: int = 0
    question_stats: dict[str, QuestionStats] = field(default_factory=dict)
    grid_groups: list[GridGroupStats] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _grid_blocks(structure: ParsedFormStructure) -> list[tuple[int, str, list[ParsedQuestion]]]:
    groups: dict[int, list[ParsedQuestion]] = {}
    order: list[int] = []
    for q in structure.questions:
        if q.grid_item_id is not None and q.is_single_choice and len(q.choice_options) >= 2:
            if q.grid_item_id not in groups:
                order.append(q.grid_item_id)
                groups[q.grid_item_id] = []
            groups[q.grid_item_id].append(q)
    blocks: list[tuple[int, str, list[ParsedQuestion]]] = []
    for gid in order:
        rows = groups[gid]
        if len(rows) < MIN_GRID_ROWS_FOR_SPSS:
            continue
        scales = [scale_values_for(r) for r in rows]
        if any(s != scales[0] for s in scales[1:]):
            continue
        title = (rows[0].grid_title or rows[0].title).strip()[:255]
        blocks.append((gid, title, rows))
    return blocks


def _is_straight_liner(answers: dict[str, Answer], grid_entries: set[str]) -> bool:
    nums = [
        a.numeric_value
        for eid, a in answers.items()
        if eid in grid_entries and a.numeric_value is not None
    ]
    return len(nums) >= MIN_GRID_ROWS_FOR_STRAIGHT_LINER and float(np.std(nums)) == 0.0


def profile_table(frame: pd.DataFrame, structure: ParsedFormStructure) -> SheetProfile:
    """Phân tích DataFrame thành thống kê theo từng câu và từng khối lưới (thuần CPU)."""
    q_stats = {q.entry_id: QuestionStats(entry_id=q.entry_id) for q in structure.questions}
    grid_blocks = _grid_blocks(structure)
    base_grids = [
        GridGroupStats(
            grid_item_id=gid,
            name=name,
            entries=[r.entry_id for r in rows],
            scale_lo=scale_values_for(rows[0])[0],
            scale_hi=scale_values_for(rows[0])[-1],
        )
        for gid, name, rows in grid_blocks
    ]

    if frame.empty or len(frame.columns) == 0:
        return SheetProfile(question_stats=q_stats, grid_groups=base_grids)

    columns = [str(c) for c in frame.columns]
    mappings = suggest_mappings(columns, structure)
    matched = [m for m in mappings if m.entry_id]
    for m in matched:
        if m.entry_id and m.entry_id in q_stats:
            q_stats[m.entry_id].matched_column = m.column

    records = build_records(frame, mappings)
    questions_by_id = {q.entry_id: q for q in structure.questions}
    navigator = PageNavigator(structure)
    grid_entry_set = {eid for g in base_grids for eid in g.entries}

    valid_answers: list[tuple[dict[str, Answer], bool]] = []
    invalid_rows = 0
    raw_texts: dict[str, list[str]] = {}
    raw_others: dict[str, list[str]] = {}

    for record in records:
        answers: dict[str, Answer] = {}
        row_error = False
        for entry_id, value in record.items():
            question = questions_by_id.get(entry_id)
            if question is None:
                continue
            try:
                coerced = coerce_cell(question, value)
            except CoercionError:
                row_error = True
                continue
            if coerced.answer is not None:
                answers[entry_id] = coerced.answer

        pages = navigator.page_history(answers)
        visited = set(pages)
        missing_required = any(
            q.page_index in visited and q.is_required and q.entry_id not in answers and q_stats[q.entry_id].matched_column
            for q in structure.questions
        )
        if row_error or missing_required:
            invalid_rows += 1
            continue

        sl = _is_straight_liner(answers, grid_entry_set)
        valid_answers.append((answers, sl))
        for q in structure.questions:
            if q.page_index not in visited:
                continue
            st = q_stats[q.entry_id]
            st.n_reached += 1
            ans = answers.get(q.entry_id)
            if ans is None:
                continue
            st.n_effective += 1
            if q.is_text:
                if ans.values:
                    raw_texts.setdefault(q.entry_id, []).append(ans.values[0])
            elif q.is_multi_select:
                st.checked_lengths.append(len(ans.values))
                for val in ans.values:
                    st.counts[val] += 1
                if ans.other_text:
                    raw_others.setdefault(q.entry_id, []).append(ans.other_text)
            elif q.options and ans.values:
                st.counts[ans.values[0]] += 1
                if ans.other_text:
                    raw_others.setdefault(q.entry_id, []).append(ans.other_text)

    for eid, texts in raw_texts.items():
        q_stats[eid].reference_examples = _sample_diverse_texts(texts)
    for eid, others in raw_others.items():
        q_stats[eid].other_samples = _top_other_samples(others)

    # Thống kê từng khối lưới SPSS (loại dòng straight-liner để không bóp méo SD và Alpha)
    non_sl = [ans for ans, sl in valid_answers if not sl]
    grid_source = non_sl if len(non_sl) >= 5 else [ans for ans, _ in valid_answers]
    for g in base_grids:
        rows_matrix: list[list[float]] = []
        for ans in grid_source:
            vals = [ans.get(eid) for eid in g.entries]
            if all(a is not None and a.numeric_value is not None for a in vals):
                rows_matrix.append([float(a.numeric_value) for a in vals if a is not None and a.numeric_value is not None])
        g.n_effective = len(rows_matrix)
        if len(rows_matrix) >= 2:
            mat = np.array(rows_matrix, dtype=float)
            g.mean = round(float(mat.mean()), 2)
            g.std = round(float(mat.std(ddof=1)), 2)
            if len(rows_matrix) >= 5:
                r_val = mean_inter_item_correlation(mat)
                a_val = cronbach_alpha(mat)
                g.r_bar = round(float(r_val), 3) if np.isfinite(r_val) else None
                g.alpha = round(float(a_val), 3) if np.isfinite(a_val) else None

    zero_options = 0
    for q in structure.questions:
        st = q_stats[q.entry_id]
        if st.n_effective > 0 and q.choice_options:
            zero_options += sum(1 for opt in q.choice_options if st.counts.get(opt.value, 0) == 0)

    straight_liners = sum(1 for _, sl in valid_answers if sl)
    warnings: list[str] = []
    if len(matched) < len(structure.questions):
        unmatched = len(structure.questions) - len(matched)
        warnings.append(f"Có {unmatched} câu trong form không khớp với cột nào trong bảng dữ liệu.")
    if invalid_rows > 0:
        warnings.append(f"Đã bỏ qua {invalid_rows} dòng lỗi / thiếu câu bắt buộc khi tính thống kê.")
    if straight_liners > 0:
        warnings.append(
            f"Đã bỏ qua {straight_liners} dòng điền trùng 1 mức điểm cho toàn bộ câu lưới khi ước lượng nhóm SPSS."
        )

    return SheetProfile(
        total_rows=len(records),
        valid_rows=len(valid_answers),
        invalid_rows=invalid_rows,
        straight_liner_rows=straight_liners,
        matched_questions=len(matched),
        zero_option_count=zero_options,
        question_stats=q_stats,
        grid_groups=base_grids,
        warnings=warnings,
    )
