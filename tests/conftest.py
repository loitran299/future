import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend.core import models  # noqa: F401
from backend.core.config import Settings


@pytest.fixture
def settings(tmp_path):
    # warmup_days=0: test cũ không bị giới hạn kênh mới; test warmup tự đặt lại
    return Settings(data_dir=tmp_path / "data", output_dir=tmp_path / "output", warmup_days=0, _env_file=None)


@pytest.fixture
def ses():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s
