"""Kiểm tra chất lượng video sau khi ghép: thời lượng, khung 9:16, có tiếng, không có đoạn im lặng dài.

Lỗi thì bước ghép báo lỗi (runner ghi `error`, thử lại, quá số lần thì `failed`), để video
hỏng không vào hàng chờ duyệt.
"""

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from backend.media import ffmpeg

_SILENCE = re.compile(r"silence_duration:\s*([0-9.]+)")


@dataclass
class QCResult:
    ok: bool
    problems: list[str] = field(default_factory=list)
    duration: float = 0.0


def longest_silence(path: Path, noise_db: int = -45, min_s: float = 1.0) -> float:
    r = subprocess.run(
        [ffmpeg.FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-af", f"silencedetect=n={noise_db}dB:d={min_s}", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return max((float(x) for x in _SILENCE.findall(r.stderr)), default=0.0)


def check_video(path: Path, width: int, height: int, min_s: float = 5, max_s: float = 65, max_silence: float = 3.0) -> QCResult:
    if not path.is_file() or path.stat().st_size < 10_000:
        return QCResult(False, ["file video không có hoặc quá nhỏ"])
    info = ffmpeg.probe(path)
    streams = info.get("streams", [])
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    problems = []
    if not (min_s <= dur <= max_s):
        problems.append(f"thời lượng {dur:.1f}s ngoài khoảng {min_s:.0f}–{max_s:.0f}s")
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if v is None:
        problems.append("không có hình")
    elif (v.get("width"), v.get("height")) != (width, height):
        problems.append(f"khung {v.get('width')}x{v.get('height')}, cần {width}x{height}")
    if not any(s.get("codec_type") == "audio" for s in streams):
        problems.append("không có tiếng")
    else:
        sil = longest_silence(path)
        if sil > max_silence:
            problems.append(f"có đoạn im lặng {sil:.1f}s (giọng đọc có thể lỗi)")
    return QCResult(not problems, problems, dur)
