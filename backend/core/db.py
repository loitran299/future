"""Kết nối SQLite (WAL mode) qua SQLModel."""

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from backend.core import models  # noqa: F401  (đăng ký bảng)
from backend.core.config import get_settings


def make_engine(url: str | None = None) -> Engine:
    settings = get_settings()
    url = url or settings.db_url
    if url.startswith("sqlite:///") and ":memory:" not in url:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})

    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _pragma(conn, _record):  # pragma: no cover - chỉ chạy khi mở kết nối
            cur = conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    return engine


def init_db(engine: Engine) -> None:
    SQLModel.metadata.create_all(engine)
    if engine.url.get_backend_name() == "sqlite":
        _add_missing_columns(engine)


def _add_missing_columns(engine: Engine) -> None:
    """Migration tối giản cho SQLite: thêm cột mới (có giá trị mặc định) vào bảng đã có.

    Chỉ thêm cột, không đổi/xoá cột. Đủ cho giai đoạn đầu; khi cần đổi cấu trúc lớn
    thì chuyển sang Alembic.
    """
    with engine.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            have = {row[1] for row in conn.exec_driver_sql(f'PRAGMA table_info("{table.name}")')}
            for col in table.columns:
                if col.name in have:
                    continue
                ddl_type = col.type.compile(dialect=engine.dialect)
                default = col.default.arg if col.default is not None and not callable(col.default.arg) else None
                if isinstance(default, bool):
                    default = int(default)
                if hasattr(default, "value"):  # Enum
                    default = default.value
                clause = f" DEFAULT {default!r}" if default is not None else ""
                conn.exec_driver_sql(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {ddl_type}{clause}')


def session(engine: Engine) -> Session:
    return Session(engine)
