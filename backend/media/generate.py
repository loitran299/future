"""Bước hình + giọng: tải ảnh sản phẩm thật, tạo clip AI từ ảnh, giọng đọc, chấm clip.

Chạy lại được: file đã có thì bỏ qua (retry không tốn thêm lượt Muse).
Clip AI lỗi hoặc bị chấm thấp thì bỏ, bước ghép sẽ dùng ảnh thật chạy zoom/pan thay vào.
"""

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import httpx

from backend.content.script import Script
from backend.media.ffmpeg import FFmpegError, frame_at
from backend.providers.base import I2VRequest, TTSProvider, VideoGenProvider, VLMProvider
from backend.providers.muse import MuseError

log = logging.getLogger(__name__)

QC_QUESTION = (
    "Ảnh 1 là ảnh sản phẩm thật. Ảnh 2 là một khung hình từ video quảng cáo làm bằng AI. "
    "Sản phẩm trong ảnh 2 có giữ đúng hình dạng, màu sắc, chi tiết như ảnh 1 không, và khung hình có bị méo, lỗi chữ, lỗi tay người không? "
    'Chấm từ 1 (sai hẳn) đến 10 (giống hệt, đẹp). Trả JSON {"score": n, "reason": "..."}'
)


@dataclass
class Media:
    images: list[str] = field(default_factory=list)  # tên file trong workdir
    clips: list[str] = field(default_factory=list)  # clip AI đã qua chấm
    rejected: list[dict] = field(default_factory=list)
    voice: str = ""

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Media":
        return cls(**json.loads(path.read_text(encoding="utf-8")))


def download_images(urls: list[str], workdir: Path, limit: int = 5, transport: httpx.BaseTransport | None = None) -> list[str]:
    names = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    with httpx.Client(timeout=30, follow_redirects=True, headers=headers, transport=transport) as http:
        for i, url in enumerate(urls[:limit], 1):
            name = f"img_{i}.jpg"
            path = workdir / name
            if not path.exists() and not url.startswith(("http://", "https://")):
                local = Path(url)  # ảnh tự lưu trên máy (đường dẫn trong cột ảnh của CSV)
                if not local.is_file():
                    log.warning("Không thấy file ảnh %s", url)
                    continue
                path.write_bytes(local.read_bytes())
            if not path.exists():
                try:
                    r = http.get(url)
                    r.raise_for_status()
                except httpx.HTTPError as e:
                    log.warning("Không tải được ảnh %s: %s", url, e)
                    continue
                path.write_bytes(r.content)
            names.append(name)
    if not names:
        raise RuntimeError("Sản phẩm không có ảnh tải được (cột ảnh trong CSV trống hoặc link ảnh hỏng)")
    return names


def _score(raw: str) -> tuple[int, str]:
    try:
        data = json.loads(raw)
        return int(float(data.get("score", 0))), str(data.get("reason", ""))
    except (ValueError, TypeError, AttributeError):
        m = re.search(r"\d+", raw or "")
        return (int(m.group()) if m else 0), (raw or "")[:200]


def make_media(
    script: Script,
    image_urls: list[str],
    workdir: Path,
    video: VideoGenProvider,
    tts: TTSProvider,
    vlm: VLMProvider | None,
    *,
    ai_clips: int,
    clip_seconds: int,
    qc_min_score: int,
    voice_style: str,
    image_transport: httpx.BaseTransport | None = None,
) -> Media:
    workdir.mkdir(parents=True, exist_ok=True)
    media = Media(images=download_images(image_urls, workdir, transport=image_transport))

    voice = workdir / "voice.mp3"
    if not voice.exists():
        tts.synthesize(script.voice_text, voice, instructions=f"{voice_style}. Đọc đúng nguyên văn, không thêm bớt chữ.")
    media.voice = voice.name

    for i in range(ai_clips):
        name = f"clip_{i + 1}.mp4"
        clip = workdir / name
        source = workdir / media.images[i % len(media.images)]
        if not clip.exists():
            prompt = script.scene_prompts[i] if i < len(script.scene_prompts) else script.scene_prompts[-1]
            try:
                video.generate_video(I2VRequest(image=source, prompt=prompt, seconds=clip_seconds, size="720x1280"), clip)
            except MuseError as e:
                media.rejected.append({"clip": name, "reason": f"lỗi tạo clip: {e}"})
                continue
        if vlm is not None:
            try:
                frame = frame_at(clip, 1.5, workdir / f"qc_{i + 1}.jpg")
                score, reason = _score(vlm.ask([source, frame], QC_QUESTION))
            except (MuseError, FFmpegError) as e:
                score, reason = 0, f"không chấm được: {e}"
            if score < qc_min_score:
                media.rejected.append({"clip": name, "score": score, "reason": reason})
                continue
        media.clips.append(name)

    media.save(workdir / "media.json")
    return media
