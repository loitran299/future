"""Bước ghép: clip AI + ảnh thật (zoom/pan) + giọng + phụ đề + giá + CTA → mp4 dọc.

Khung hình không đúng 9:16 được đặt giữa nền mờ của chính nó, nên ảnh vuông của Shopee
vẫn đầy khung. Phụ đề/giá/CTA vẽ bằng file ASS (libass).
"""

import random
import shutil
from dataclasses import dataclass
from pathlib import Path

from backend.content.script import Script
from backend.media.ffmpeg import duration, run, size
from backend.media.generate import Media

FPS = 30


@dataclass
class ComposeOptions:
    width: int = 1080
    height: int = 1920
    clip_seconds: float = 5
    font_name: str = "Arial"
    music: Path | None = None
    music_volume: float = 0.12
    cta_text: str = "Link ở bình luận ghim"  # theo nền tảng (backend/content/platforms.py)


def _fit(width: int, height: int) -> str:
    """Filter: nền mờ phủ kín khung + ảnh gốc vừa khung đặt giữa."""
    return (
        f"split[a][b];[a]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},boxblur=24:2[bg];"
        f"[b]scale={width}:{height}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
    )


def _clip_segment(src: Path, out: Path, seconds: float, o: ComposeOptions) -> None:
    run(["-i", str(src), "-t", f"{seconds:.2f}", "-an", "-filter_complex",
         f"[0:v]fps={FPS},{_fit(o.width, o.height)},format=yuv420p,setsar=1[v]", "-map", "[v]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(out)])


def _image_segment(src: Path, out: Path, seconds: float, o: ComposeOptions, zoom_in: bool) -> None:
    w, h = size(src)
    frames = max(int(seconds * FPS), 1)
    # ảnh lớn nhất vừa khung (chừa chỗ cho giá và phụ đề), kích thước chẵn cho zoompan
    k = min((o.width - 80) / w, (o.height - 560) / h)
    fw, fh = int(w * k) // 2 * 2, int(h * k) // 2 * 2
    z = f"min(1+0.0009*on,1.12)" if zoom_in else f"max(1.12-0.0009*on,1)"
    fg = f"scale={fw * 2}:{fh * 2},zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={fw}x{fh}:fps={FPS}"
    bg = f"scale={o.width}:{o.height}:force_original_aspect_ratio=increase,crop={o.width}:{o.height},boxblur=30:2,loop={frames}:1:0,fps={FPS}"
    run(["-loop", "1", "-i", str(src), "-t", f"{seconds:.2f}", "-filter_complex",
         f"[0:v]split[a][b];[a]{bg}[bg];[b]{fg}[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2-120,format=yuv420p,setsar=1[v]",
         "-map", "[v]", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(out)])


def plan_segments(clips: list[str], images: list[str], total: float, clip_seconds: float) -> list[tuple[str, str, float]]:
    """Danh sách (loại, file, giây): xen kẽ clip AI và ảnh thật cho tới khi đủ `total` giây.

    Clip đầu tiên (nếu có) mở video; ảnh dài 2,5–4 giây; không vượt quá `total`.
    """
    segs: list[tuple[str, str, float]] = []
    left = total
    ci = ii = 0
    want_clip = bool(clips)
    while left > 0.05:
        if want_clip and ci < len(clips):
            d = min(clip_seconds, left)
            segs.append(("clip", clips[ci], d))
            ci += 1
        else:
            d = min(3.2, left)
            if left - d < 1.5:  # đoạn cuối quá ngắn thì gộp vào đoạn này
                d = left
            segs.append(("image", images[ii % len(images)], d))
            ii += 1
        left -= d
        want_clip = not want_clip
    return segs


def _ass_time(t: float) -> str:
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(text: str) -> str:
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def build_ass(script: Script, voice_seconds: float, total: float, price_text: str, o: ComposeOptions) -> str:
    """Phụ đề chia theo số ký tự mỗi câu; giá ở trên; CTA ở 2,5 giây cuối."""
    parts = [script.hook, *script.lines]
    weights = [max(len(p), 1) for p in parts]
    unit = voice_seconds / sum(weights)
    events, t = [], 0.0
    for p, w in zip(parts, weights):
        events.append(f"Dialogue: 0,{_ass_time(t)},{_ass_time(t + w * unit)},Sub,,0,0,0,,{_esc(p)}")
        t += w * unit
    if price_text:
        events.append(f"Dialogue: 1,{_ass_time(0)},{_ass_time(total)},Price,,0,0,0,,{_esc(price_text)}")
    events.append(f"Dialogue: 1,{_ass_time(max(total - 2.5, 0))},{_ass_time(total)},Cta,,0,0,0,,{_esc(o.cta_text)}")
    W, H, f = o.width, o.height, o.font_name
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{f},68,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,5,2,2,70,70,{int(H * 0.2)},1
Style: Price,{f},64,&H0000E1FF,&H0000E1FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,3,14,0,8,60,60,{int(H * 0.06)},1
Style: Cta,{f},62,&H00FFFFFF,&H00FFFFFF,&H002D2DEE,&H002D2DEE,1,0,0,0,100,100,0,0,3,16,0,2,60,60,{int(H * 0.07)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(events) + "\n"


def price_label(price_vnd: int) -> str:
    return (f"Chỉ {price_vnd:,}đ".replace(",", ".")) if price_vnd else ""


def compose(workdir: Path, script: Script, media: Media, price_vnd: int, o: ComposeOptions) -> Path:
    voice = workdir / media.voice
    workdir = workdir.resolve()
    voice_s = duration(voice)
    total = round(voice_s + 0.8, 2)
    tmp = workdir / "_parts"
    tmp.mkdir(exist_ok=True)
    try:
        listing = []
        for k, (kind, name, secs) in enumerate(plan_segments(media.clips, media.images, total, o.clip_seconds)):
            seg = tmp / f"seg_{k:02d}.mp4"
            if kind == "clip":
                _clip_segment(workdir / name, seg, secs, o)
            else:
                _image_segment(workdir / name, seg, secs, o, zoom_in=k % 2 == 0)
            listing.append(f"file '{seg.name}'")
        (tmp / "list.txt").write_text("\n".join(listing) + "\n", encoding="utf-8")
        run(["-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "visual.mp4"], cwd=tmp)

        (workdir / "subs.ass").write_text(build_ass(script, voice_s, total, price_label(price_vnd), o), encoding="utf-8")
        # chạy trong workdir để đường dẫn subs.ass không có ký tự ổ đĩa (Windows)
        args = ["-i", "_parts/visual.mp4", "-i", media.voice]
        audio = "[1:a]apad[a]"
        if o.music:
            args += ["-stream_loop", "-1", "-i", str(o.music.resolve())]
            audio = f"[1:a]apad[v1];[2:a]volume={o.music_volume}[m];[v1][m]amix=inputs=2:duration=first:normalize=0[a]"
        run([*args, "-filter_complex", f"[0:v]ass=subs.ass[v];{audio}", "-map", "[v]", "-map", "[a]",
             "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-c:a", "aac", "-b:a", "160k",
             "-movflags", "+faststart", "video.mp4"], cwd=workdir)
        run(["-ss", "0.4", "-i", "video.mp4", "-frames:v", "1", "-q:v", "3", "thumb.jpg"], cwd=workdir)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    (workdir / "caption.txt").write_text(f"{script.caption}\n\n{' '.join(script.hashtags)}\n", encoding="utf-8")
    return workdir / "video.mp4"


def pick_music(music_dir: Path | None, seed: int) -> Path | None:
    if not music_dir or not music_dir.is_dir():
        return None
    files = sorted(music_dir.glob("*.mp3"))
    return random.Random(seed).choice(files) if files else None
