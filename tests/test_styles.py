"""Phong cách hình theo kênh: chọn cố định, phụ đề/tiêu đề hook, ảnh lia (ffmpeg thật nếu có)."""

import shutil
import subprocess

import pytest

from backend.compose.styles import STYLES, style_for
from backend.compose.video import ComposeOptions, build_ass, compose
from backend.content.script import Script
from backend.content.templates import TEMPLATES
from backend.media.ffmpeg import duration
from backend.media.generate import Media

SCRIPT = Script(hook="Nồi chiên này đỉnh", lines=["Câu một.", "Câu hai."], caption="c", hashtags=[], comment="", scene_prompts=[], template="review")


def test_style_for():
    assert style_for("news", "bep01").key == "news"
    auto = style_for("", "bep01")
    assert auto is style_for("khong-co", "bep01") and auto.key in STYLES
    assert len({style_for("", f"kenh{i}").key for i in range(20)}) >= 3  # các kênh nhận phong cách khác nhau


def test_ass_follows_style():
    pop = build_ass(SCRIPT, 6, 7, "Chỉ 1đ", ComposeOptions(style=STYLES["pop"]))
    assert ",Title,,0,0,0,,NỒI CHIÊN NÀY ĐỈNH" in pop and "Style: Title" in pop
    classic = build_ass(SCRIPT, 6, 7, "", ComposeOptions(word_subs=False))
    assert ",Sub,,0,0,0,,Nồi chiên này đỉnh" in classic and ",Title," not in classic


def test_templates_unique():
    keys = [t.key for t in TEMPLATES]
    assert len(keys) == len(set(keys)) >= 10


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="cần ffmpeg")
def test_compose_pan_style(tmp_path):
    ff = lambda *a: subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True)  # noqa: E731
    ff("-f", "lavfi", "-i", "testsrc=size=600x600", "-frames:v", "1", str(tmp_path / "img.jpg"))
    ff("-f", "lavfi", "-i", "sine=frequency=300:duration=4", "-c:a", "libmp3lame", str(tmp_path / "voice.mp3"))
    out = compose(tmp_path, SCRIPT, Media(images=["img.jpg"], voice="voice.mp3"), 0,
                  ComposeOptions(width=360, height=640, style=STYLES["clean"]))
    assert out.exists() and duration(out) == pytest.approx(4.8, abs=0.3)


def test_word_subs_karaoke():
    from backend.compose.video import word_chunks

    assert word_chunks("Một hai ba bốn, năm.") == [["Một", "hai", "ba"], ["bốn,"], ["năm."]]
    ass = build_ass(SCRIPT, 6, 7, "", ComposeOptions())
    subs = [line for line in ass.splitlines() if ",Sub," in line and line.startswith("Dialogue")]
    assert len(subs) >= 4 and all("\\kf" in line for line in subs)
    assert "Style: Sub,Arial,85,&H0000E1FF,&H00FFFFFF," in ass  # từ đang đọc màu vàng, chữ thường màu trắng
