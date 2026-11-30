"""Gọi ffmpeg/ffprobe (cần có trong PATH, hoặc đặt FFMPEG_PATH / FFPROBE_PATH)."""

import json
import os
import subprocess
from pathlib import Path

FFMPEG = os.environ.get("FFMPEG_PATH", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE_PATH", "ffprobe")


class FFmpegError(RuntimeError):
    pass


def run(args: list[str], cwd: Path | None = None) -> None:
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *args]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise FFmpegError(f"ffmpeg lỗi ({r.returncode}): {r.stderr.strip()[-600:]}")


def probe(path: Path) -> dict:
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=width,height,codec_type", "-of", "json", str(path)],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        raise FFmpegError(f"ffprobe không đọc được {path.name}: {r.stderr.strip()[-300:]}")
    return json.loads(r.stdout)


def duration(path: Path) -> float:
    return float(probe(path).get("format", {}).get("duration") or 0.0)


def size(path: Path) -> tuple[int, int]:
    for s in probe(path).get("streams", []):
        if s.get("width"):
            return int(s["width"]), int(s["height"])
    raise FFmpegError(f"Không đọc được kích thước {path.name}")


def frame_at(video: Path, seconds: float, out: Path) -> Path:
    run(["-ss", f"{seconds:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "3", str(out)])
    return out
