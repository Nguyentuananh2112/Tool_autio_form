"""Xuất bảng Codebook + thống kê nhanh (Sheet 3 Excel) và file SPSS .sav có nhãn tiếng Việt (Đợt 2 #6)."""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.models import SubmissionLog
from app.schemas.campaign_schema import SpssGroupConfig
from app.schemas.form_schema import ParsedFormStructure, ParsedQuestion
from app.services.spss.scales import numeric_codes
from app.services.spss.statistics import cronbach_alpha


def _values(payload: dict[str, Any], key: str) -> list[str]:
    raw = payload.get(key)
    if raw is None:
        return []
    return [str(v) for v in raw] if isinstance(raw, list) else [str(raw)]


def _code_map_label(question: ParsedQuestion) -> str:
    if question.is_multi_select:
        return "0=Không chọn; 1=Có chọn"
    if not question.options:
        return ""
    codes = numeric_codes(question)
    parts = [f"{codes[o.value]}={o.label}" for o in question.options if o.value in codes]
    return "; ".join(parts)


def build_codebook_frame(
    structure: ParsedFormStructure,
    logs: Sequence[SubmissionLog],
    spss_groups: Sequence[SpssGroupConfig] = (),
) -> pd.DataFrame:
    """Bảng quy ước mã hóa + Mean / SD thực tế + Cronbach's Alpha từng nhóm SPSS."""
    ok_logs = [log for log in logs if log.is_success]
    rows: list[dict[str, Any]] = []
    numeric_cols: dict[str, list[float | None]] = {}

    for idx, q in enumerate(structure.questions, start=1):
        var_code = f"Q{idx}"
        codes = numeric_codes(q) if (q.options and not q.is_multi_select) else {}
        vals: list[float] = []
        col_series: list[float | None] = []
        for log in ok_logs:
            raw_vals = _values(log.payload_sent, f"entry.{q.entry_id}")
            if codes and raw_vals and raw_vals[0] in codes:
                v = float(codes[raw_vals[0]])
                vals.append(v)
                col_series.append(v)
            else:
                col_series.append(None)
        numeric_cols[q.entry_id] = col_series
        mean_val = round(float(np.mean(vals)), 3) if vals else None
        std_val = round(float(np.std(vals, ddof=1)), 3) if len(vals) >= 2 else None
        rows.append({
            "Mã biến": var_code,
            "Câu hỏi": q.title,
            "Loại": q.type_name,
            "N hợp lệ": len(vals) if codes else sum(1 for log in ok_logs if _values(log.payload_sent, f"entry.{q.entry_id}")),
            "Trung bình": mean_val,
            "Độ lệch chuẩn": std_val,
            "Quy ước mã số": _code_map_label(q),
        })

    for group in spss_groups:
        series_list = [numeric_cols.get(eid, []) for eid in group.entries]
        if len(series_list) >= 2 and ok_logs:
            complete_rows = [
                [float(series_list[j][i]) for j in range(len(series_list))]
                for i in range(len(ok_logs))
                if all(series_list[j][i] is not None for j in range(len(series_list)))
            ]
            alpha = round(float(cronbach_alpha(np.array(complete_rows, dtype=float))), 3) if len(complete_rows) >= 3 else None
            rows.append({
                "Mã biến": f"SPSS_{group.group_id[:16]}",
                "Câu hỏi": f"[Nhóm SPSS] {group.name} ({len(group.entries)} câu)",
                "Loại": "CRONBACH_ALPHA",
                "N hợp lệ": len(complete_rows),
                "Trung bình": alpha,
                "Độ lệch chuẩn": None,
                "Quy ước mã số": f"Alpha thực tế = {alpha}" if alpha is not None else "Chưa đủ mẫu (cần ≥ 3)",
            })

    return pd.DataFrame(rows)


def to_sav_bytes(structure: ParsedFormStructure, logs: Sequence[SubmissionLog]) -> bytes:
    """Xuất file .sav chuẩn IBM SPSS: tên biến ASCII (Q1..Qn), nhãn biến & nhãn giá trị UTF-8 tiếng Việt."""
    import pyreadstat

    ok_logs = [log for log in logs if log.is_success]
    data: dict[str, list[Any]] = {"STT": [log.sequence_number for log in ok_logs]}
    column_labels: list[str] = ["Số thứ tự phản hồi"]
    value_labels: dict[str, dict[int, str]] = {}

    for idx, q in enumerate(structure.questions, start=1):
        base = f"Q{idx}"
        if q.is_multi_select:
            for opt_idx, opt in enumerate(q.options, start=1):
                col = f"{base}_{opt_idx}"
                col_vals: list[Any] = []
                for log in ok_logs:
                    chosen = _values(log.payload_sent, f"entry.{q.entry_id}")
                    col_vals.append((1 if opt.value in chosen else 0) if chosen else np.nan)
                data[col] = col_vals
                column_labels.append(f"{q.title} [{opt.label}]")
                value_labels[col] = {0: "Không chọn", 1: "Có chọn"}
        elif q.options:
            codes = numeric_codes(q)
            col_vals = []
            for log in ok_logs:
                chosen = _values(log.payload_sent, f"entry.{q.entry_id}")
                code = codes.get(chosen[0]) if chosen else None
                col_vals.append(float(code) if code is not None else np.nan)
            data[base] = col_vals
            column_labels.append(q.title)
            value_labels[base] = {int(codes[o.value]): o.label for o in q.options if o.value in codes}
        else:
            col_vals = []
            for log in ok_logs:
                chosen = _values(log.payload_sent, f"entry.{q.entry_id}")
                col_vals.append("; ".join(chosen) if chosen else "")
            data[base] = col_vals
            column_labels.append(q.title)

    frame = pd.DataFrame(data)
    with tempfile.TemporaryDirectory() as tmpdir:
        out_path = Path(tmpdir) / "export.sav"
        pyreadstat.write_sav(
            frame,
            str(out_path),
            column_labels=column_labels,
            variable_value_labels=value_labels,
        )
        return out_path.read_bytes()
