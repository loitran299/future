"""Kiểm tra video trùng: mã khung hình, khoảng cách, tìm video gần giống (cần ffmpeg)."""

import shutil
import subprocess
from datetime import date

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend.core.models import Channel, Product, Video, VideoStatus
from backend.ops.dedup import distance, find_similar, frame_hash

HAS_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")


def _make(out, src):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", src,
                    "-pix_fmt", "yuv420p", str(out)], check=True)


def test_distance():
    a = "00000000000000ff,0000000000000000,ffffffffffffffff"
    assert distance(a, a) == 0
    assert distance(a, "00000000000000fe,0000000000000000,ffffffffffffffff") == 1
    assert distance(a, "00") == 64


@pytest.mark.skipif(not HAS_FFMPEG, reason="cần ffmpeg")
def test_similar_videos_detected(tmp_path):
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    _make(a, "testsrc=size=360x640:rate=24:duration=4")
    _make(b, "testsrc=size=720x1280:rate=24:duration=4")  # cùng hình, khác độ phân giải
    ha, hb = frame_hash(a), frame_hash(b)
    assert distance(ha, hb) <= 8

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(Product(id=1, url="u", name="n"))
        s.add(Channel(id=1, code="c1", platform="tiktok"))
        s.add(Channel(id=2, code="c2", platform="facebook"))
        old = Video(id=1, product_id=1, channel_id=1, run_date=date(2026, 12, 1), status=VideoStatus.QUEUED, frame_hash=ha)
        new = Video(id=2, product_id=1, channel_id=2, run_date=date(2026, 12, 3))
        s.add(old)
        s.add(new)
        s.commit()
        assert find_similar(s, new, hb).id == 1
        assert find_similar(s, new, "ffffffffffffffff,ffffffffffffffff,ffffffffffffffff") is None
        old.status = VideoStatus.REJECTED
        s.add(old)
        s.commit()
        assert find_similar(s, new, hb) is None  # video đã bỏ không tính
