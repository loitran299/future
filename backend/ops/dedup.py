"""Phát hiện video gần giống nhau (perceptual hash khung hình) để không đăng hai video na ná lên hai kênh.

Mỗi video sau khi ghép lấy 3 khung (20%, 50%, 80% thời lượng), thu về ảnh xám 9x8 và tính
dHash 64 bit. Hai video "gần giống" khi cả 3 khung cách nhau không quá `max_bits` bit.
Chỉ cảnh báo trên trang duyệt (`videos.dup_of`), người quyết định bỏ hay giữ.
"""

import subprocess
from datetime import timedelta
from pathlib import Path

from sqlmodel import Session, select

from backend.core.models import Video, VideoStatus
from backend.media import ffmpeg

_ACTIVE = (VideoStatus.COMPOSED, VideoStatus.QUEUED, VideoStatus.APPROVED, VideoStatus.POSTED)


def _dhash_at(path: Path, t: float) -> int:
    r = subprocess.run(
        [ffmpeg.FFMPEG, "-hide_banner", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
         "-vf", "scale=9:8:flags=area,format=gray", "-f", "rawvideo", "-"],
        capture_output=True,
    )
    px = r.stdout
    if r.returncode != 0 or len(px) < 72:
        raise ffmpeg.FFmpegError(f"không lấy được khung {t:.1f}s của {path.name}")
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (px[y * 9 + x] > px[y * 9 + x + 1])
    return bits


def frame_hash(path: Path) -> str:
    d = ffmpeg.duration(path)
    return ",".join(f"{_dhash_at(path, d * k):016x}" for k in (0.2, 0.5, 0.8))


def distance(a: str, b: str) -> int:
    """Khoảng cách lớn nhất (bit) giữa các khung tương ứng của hai mã."""
    pa, pb = a.split(","), b.split(",")
    if len(pa) != len(pb):
        return 64
    return max(bin(int(x, 16) ^ int(y, 16)).count("1") for x, y in zip(pa, pb))


def find_similar(session: Session, video: Video, fhash: str, days: int = 30, max_bits: int = 8) -> Video | None:
    """Video khác (kênh khác hoặc cùng kênh) trong `days` ngày có mã gần giống nhất, hoặc None."""
    since = video.run_date - timedelta(days=days)
    rows = session.exec(
        select(Video).where(Video.id != video.id, Video.frame_hash != "", Video.run_date >= since, Video.status.in_(_ACTIVE))
    ).all()
    best, best_d = None, max_bits + 1
    for other in rows:
        d = distance(fhash, other.frame_hash)
        if d < best_d:
            best, best_d = other, d
    return best
