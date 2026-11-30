"""Ghi mỗi lần gọi muse-bridge vào bảng `muse_usage`."""

from sqlalchemy.engine import Engine
from sqlmodel import Session

from backend.core.models import MuseUsage


def db_recorder(engine: Engine):
    def record(kind: str, ok: bool, status: int, error_code: str, seconds: float, note: str) -> None:
        with Session(engine) as s:
            s.add(MuseUsage(kind=kind, ok=ok, status_code=status, error_code=error_code, seconds=round(seconds, 2), note=note))
            s.commit()

    return record
