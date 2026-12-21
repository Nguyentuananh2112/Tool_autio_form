from collections.abc import AsyncIterator
import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.core.config import Settings
from app.core.database import AsyncSessionLocal, backup_sqlite_file, create_engine_for, init_db
from tests.db_helpers import reset_database
from app.models import Campaign, CampaignStatus, Form, QuestionRule, SubmissionLog


@pytest.fixture
async def fresh_db() -> AsyncIterator[None]:
    await init_db()
    yield
    await reset_database()


async def _seed() -> Campaign:
    async with AsyncSessionLocal() as session:
        form = Form(title="Khảo sát thử", view_url="v", submit_url="s", parsed_structure={"questions": []})
        campaign = Campaign(form=form, name="Đợt 1", total_target=10, schedule_config={"mode": "BURST"})
        campaign.question_rules.append(QuestionRule(entry_id="123", question_type=2, config_json={"weights": {}}))
        session.add(campaign)
        await session.flush()
        session.add(SubmissionLog(
            campaign_id=campaign.id, sequence_number=1, engine_used="HTTPX",
            status_code=200, is_success=True, payload_sent={"entry.123": ["Nam"]},
        ))
        await session.commit()
        return campaign


async def test_defaults_and_json_roundtrip(fresh_db: None) -> None:
    campaign = await _seed()
    async with AsyncSessionLocal() as session:
        stored = await session.get(Campaign, campaign.id)
        assert stored is not None
        assert stored.status == CampaignStatus.IDLE
        assert stored.spss_groups == [] and stored.proxy_list == []
        assert stored.use_playwright_fallback is True
        log = (await session.execute(select(SubmissionLog))).scalar_one()
        assert log.id == 1 and log.payload_sent == {"entry.123": ["Nam"]}


async def test_deleting_form_cascades(fresh_db: None) -> None:
    campaign = await _seed()
    async with AsyncSessionLocal() as session:
        form = await session.get(Form, campaign.form_id)
        await session.delete(form)
        await session.commit()
        for model in (Campaign, QuestionRule, SubmissionLog):
            count = (await session.execute(select(func.count()).select_from(model))).scalar_one()
            assert count == 0, model.__name__


async def test_backup_truoc_khi_them_cot_va_khong_sao_luu_thua(tmp_path: Path) -> None:
    """TC-9A-1 & TC-9A-2 (RISK-008): chỉ tạo bản sao lưu khi thực sự nâng cấp schema, giữ tối đa 3 bản."""
    db_file = tmp_path / "auto_form.db"
    # Giả lập CSDL phiên bản cũ (bảng forms thiếu cột logic_map)
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "CREATE TABLE forms ("
            "id VARCHAR(32) PRIMARY KEY, title TEXT NOT NULL, view_url TEXT NOT NULL, "
            "submit_url TEXT NOT NULL, parsed_structure JSON NOT NULL, is_demo BOOLEAN DEFAULT 0, "
            "created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
        )
        conn.execute(
            "INSERT INTO forms (id, title, view_url, submit_url, parsed_structure) "
            "VALUES ('f1', 'Form cũ', 'v', 's', '{}')"
        )
        conn.commit()

    test_engine = create_engine_for(Settings(DATA_DIR=tmp_path, DATABASE_URL=f"sqlite+aiosqlite:///{db_file.as_posix()}"))
    try:
        await init_db(test_engine)
        backups = list(tmp_path.glob("auto_form.db.bak.*"))
        assert len(backups) == 1
        # Bản sao lưu phản ánh trạng thái TRƯỚC khi ALTER TABLE (chưa có cột logic_map) và giữ dữ liệu cũ
        bak_conn = sqlite3.connect(backups[0])
        try:
            cols = {row[1] for row in bak_conn.execute("PRAGMA table_info(forms)")}
            assert "logic_map" not in cols
            assert bak_conn.execute("SELECT title FROM forms WHERE id='f1'").fetchone() == ("Form cũ",)
        finally:
            bak_conn.close()
        # DB chính đã được thêm cột logic_map và giữ nguyên dữ liệu cũ
        main_conn = sqlite3.connect(db_file)
        try:
            cols = {row[1] for row in main_conn.execute("PRAGMA table_info(forms)")}
            assert "logic_map" in cols
            assert main_conn.execute("SELECT title FROM forms WHERE id='f1'").fetchone() == ("Form cũ",)
        finally:
            main_conn.close()

        # Khởi động lại khi DB đã đủ cột → không tạo thêm file .bak rác
        await init_db(test_engine)
        assert len(list(tmp_path.glob("auto_form.db.bak.*"))) == 1
    finally:
        await test_engine.dispose()

    # Kiểm tra dọn bản sao lưu cũ: tạo 5 lần nhưng chỉ giữ tối đa 3 bản mới nhất
    for _ in range(5):
        backup_sqlite_file(db_file, max_backups=3)
    assert len(list(tmp_path.glob("auto_form.db.bak.*"))) == 3
