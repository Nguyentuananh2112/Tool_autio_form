"""Kết nối SQLite bất đồng bộ (SQLAlchemy 2.0 + aiosqlite) cho app desktop."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager, closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import MetaData, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, settings

logger = logging.getLogger(__name__)

# Quy ước đặt tên constraint giúp Alembic autogenerate ổn định.
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _apply_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
    """SQLite mặc định TẮT khóa ngoại → phải bật để ON DELETE CASCADE hoạt động."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")  # cho phép đọc trong lúc worker đang ghi log
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
    finally:
        cursor.close()


def create_engine_for(app_settings: Settings) -> AsyncEngine:
    if app_settings.is_in_memory_db:
        # Mọi session phải dùng chung một kết nối, nếu không mỗi kết nối là một DB rỗng riêng
        new_engine = create_async_engine(
            app_settings.DATABASE_URL,
            echo=app_settings.DB_ECHO,
            poolclass=StaticPool,
            connect_args={"check_same_thread": False},
        )
    else:
        app_settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
        new_engine = create_async_engine(
            app_settings.DATABASE_URL,
            echo=app_settings.DB_ECHO,
            connect_args={"timeout": 30},
        )
    event.listen(new_engine.sync_engine, "connect", _apply_sqlite_pragmas)
    return new_engine


engine: AsyncEngine = create_engine_for(settings)

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency cho FastAPI: mỗi request một session, rollback nếu có lỗi."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """Session có commit/rollback tự động, dùng cho background worker."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Cột thêm sau khi đã có người dùng: create_all không sửa bảng cũ nên thêm bằng ALTER TABLE.
# Chỉ thêm cột cho phép NULL (an toàn với dữ liệu sẵn có).
ADDED_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("forms", "logic_map", "JSON"),
    ("campaigns", "logic_map", "JSON"),
    ("campaigns", "status_reason", "TEXT"),
    ("campaigns", "email_config", "JSON"),
)
MAX_DB_BACKUPS = 3


def _missing_columns(sync_conn: Any) -> list[tuple[str, str, str]]:
    missing: list[tuple[str, str, str]] = []
    for table, column, ddl_type in ADDED_COLUMNS:
        existing = {row[1] for row in sync_conn.exec_driver_sql(f"PRAGMA table_info({table})")}
        if existing and column not in existing:
            missing.append((table, column, ddl_type))
    return missing


def backup_sqlite_file(db_path: Path, *, max_backups: int = MAX_DB_BACKUPS) -> Path | None:
    """Sao lưu nguyên vẹn file SQLite (kể cả trang WAL) trước khi nâng cấp schema (RISK-008)."""
    if not db_path.exists() or db_path.stat().st_size == 0:
        return None
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
    backup_path = db_path.with_name(f"{db_path.name}.bak.{stamp}")
    try:
        with closing(sqlite3.connect(db_path)) as src, closing(sqlite3.connect(backup_path)) as dst:
            src.backup(dst)
        logger.info("Đã sao lưu CSDL trước khi nâng cấp schema: %s", backup_path.name)
    except OSError:
        logger.warning("Không thể sao lưu CSDL tới %s", backup_path, exc_info=True)
        return None

    pattern = f"{db_path.name}.bak.*"
    backups = sorted(
        (p for p in db_path.parent.glob(pattern) if not p.name.endswith(("-wal", "-shm"))),
        key=lambda p: p.name,
        reverse=True,
    )
    for stale in backups[max_backups:]:
        for suffix in ("", "-wal", "-shm"):
            target = stale.with_name(stale.name + suffix)
            if target.exists():
                try:
                    target.unlink()
                except OSError:
                    logger.debug("Không xoá được bản sao lưu cũ %s", target)
    return backup_path


def _sqlite_file_path(target_engine: AsyncEngine) -> Path | None:
    db_name = target_engine.url.database
    if not db_name or db_name == ":memory:":
        return None
    return Path(db_name)


def _add_missing_columns(sync_conn: Any, db_path: Path | None = None) -> None:
    missing = _missing_columns(sync_conn)
    if not missing:
        return
    if db_path is not None:
        backup_sqlite_file(db_path)
    for table, column, ddl_type in missing:
        sync_conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")
        logger.info("Đã thêm cột %s.%s", table, column)


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """Tạo bảng nếu chưa có và tự sao lưu trước khi bổ sung cột mới cho CSDL phiên bản cũ."""
    import app.models  # noqa: F401  # đăng ký toàn bộ model vào Base.metadata

    active_engine = target_engine or engine
    db_path = _sqlite_file_path(active_engine)
    try:
        async with active_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.run_sync(_add_missing_columns, db_path)
    except SQLAlchemyError:
        logger.exception("Không thể khởi tạo schema cơ sở dữ liệu")
        raise


async def check_db_connection() -> bool:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except (SQLAlchemyError, OSError):
        logger.exception("Kiểm tra kết nối cơ sở dữ liệu thất bại")
        return False


async def dispose_engine() -> None:
    await engine.dispose()
