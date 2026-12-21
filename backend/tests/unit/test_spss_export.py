"""Unit tests cho #6 Xuất Sheet 3 Codebook & Thống kê (Excel) và file .sav SPSS (UTF-8 nhãn tiếng Việt)."""

from __future__ import annotations

import io
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import openpyxl
import pyreadstat

from app.schemas.campaign_schema import SpssGroupConfig
from app.schemas.form_schema import QuestionType
from app.services import export_service, spss_export
from tests.unit.spss_factories import form, option, question, section


def _sample_logs():
    rows = [
        {"entry.1": ["4"], "entry.2": ["4"], "entry.3": ["Nhanh", "Rẻ"], "entry.4": ["Rất ổn"]},
        {"entry.1": ["5"], "entry.2": ["5"], "entry.3": ["Nhanh"], "entry.4": ["Tốt lắm"]},
        {"entry.1": ["2"], "entry.2": ["2"], "entry.3": ["Rẻ"], "entry.4": ["Bình thường"]},
        {"entry.1": ["3"], "entry.2": ["4"], "entry.3": ["Nhanh", "Rẻ"], "entry.4": ["Ổn"]},
    ]
    return [
        SimpleNamespace(
            sequence_number=i + 1,
            executed_at=datetime(2026, 12, 21, 12, i, tzinfo=UTC),
            is_success=True,
            engine_used="HTTPX",
            status_code=200,
            error_detail=None,
            payload_sent={**p, "pageHistory": "0"},
        )
        for i, p in enumerate(rows)
    ]


def test_excel_co_sheet_codebook_va_sav_doc_lai_dung_nhan_tieng_viet(tmp_path: Path) -> None:
    likert = [option(str(i)) for i in range(1, 6)]
    structure = form(
        [section(0, None)],
        [
            question("1", QuestionType.LINEAR_SCALE, likert, required=True, title="Mức độ hài lòng"),
            question("2", QuestionType.LINEAR_SCALE, likert, required=True, title="Đánh giá chất lượng"),
            question("3", QuestionType.CHECKBOX, [option("Nhanh"), option("Rẻ")], title="Ưu điểm nổi bật"),
            question("4", QuestionType.SHORT_ANSWER, [], title="Góp ý thêm"),
        ],
    )
    logs = _sample_logs()
    groups = [SpssGroupConfig(group_id="g1", name="Hài lòng", mean=3.8, std=0.8, alpha_target=0.8, entries=["1", "2"])]

    # 1) Excel có đủ 3 sheet kể cả Codebook & Thống kê (có Cronbach's Alpha)
    codebook = spss_export.build_codebook_frame(structure, logs, groups)
    xlsx = export_service.to_xlsx_bytes(
        export_service.build_text_frame(structure, logs),
        export_service.build_numeric_frame(structure, logs),
        codebook,
    )
    wb = openpyxl.load_workbook(io.BytesIO(xlsx))
    assert wb.sheetnames == ["Dữ liệu", "SPSS (mã số)", "Codebook & Thống kê"]
    assert any("CRONBACH_ALPHA" == row[2] for row in wb["Codebook & Thống kê"].iter_rows(values_only=True))

    # 2) File .sav đọc lại bằng pyreadstat giữ đúng nhãn tiếng Việt và quy ước mã số
    sav_bytes = spss_export.to_sav_bytes(structure, logs)
    sav_file = tmp_path / "out.sav"
    sav_file.write_bytes(sav_bytes)
    df, meta = pyreadstat.read_sav(str(sav_file))
    assert len(df) == 4
    assert list(df.columns) == ["STT", "Q1", "Q2", "Q3_1", "Q3_2", "Q4"]
    assert meta.column_names_to_labels["Q1"] == "Mức độ hài lòng"
    assert meta.column_names_to_labels["Q3_1"] == "Ưu điểm nổi bật [Nhanh]"
    assert meta.variable_value_labels["Q3_1"] == {0: "Không chọn", 1: "Có chọn"}
    assert meta.variable_value_labels["Q1"][5] == "5"
