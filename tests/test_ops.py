"""aff doctor, kiểm tra chất lượng video sau khi ghép, báo Telegram khi chạy đêm."""

import shutil
import subprocess

import httpx
import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend.core import config
from backend.core.models import Channel, Product
from backend.ops.doctor import check_db, check_disk, check_muse, format_checks, run_doctor
from backend.ops.qc import check_video

HAS_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")


def _engine():
    e = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(e)
    return e


def test_check_db_and_disk(settings):
    e = _engine()
    assert [c.level for c in check_db(e, settings)] == ["fail", "fail"]
    with Session(e) as s:
        s.add(Channel(code="bep01", platform="tiktok", daily_quota=2))
        s.add(Product(url="u", name="x", score=1))
        s.commit()
    db = check_db(e, settings)
    assert [c.level for c in db] == ["ok", "warn"] and "tối đa 2 video" in db[0].detail
    assert check_disk(settings).level in ("ok", "warn")


def test_check_muse():
    ok = httpx.MockTransport(lambda r: httpx.Response(200, json={"data": [{"id": "a"}, {"id": "b"}]}))
    s = config.Settings(_env_file=None)
    assert check_muse(s, transport=ok)[0].level == "ok"
    down = httpx.MockTransport(lambda r: (_ for _ in ()).throw(httpx.ConnectError("refused")))
    res = check_muse(s, transport=down)
    assert res[0].level == "fail" and "/v1/models" in res[0].detail

    def deep(req):
        if req.url.path == "/v1/models":
            return httpx.Response(200, json={"data": []})
        if req.url.path == "/v1/chat/completions":
            return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]})
        return httpx.Response(500, json={"error": {"message": "tts hỏng"}})

    levels = {c.name: c.level for c in check_muse(s, deep=True, transport=httpx.MockTransport(deep))}
    assert levels == {"muse-bridge": "ok", "muse chat": "ok", "muse giọng đọc": "fail"}


def test_run_doctor_format(settings):
    checks = run_doctor(_engine(), settings, muse_transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    text = format_checks(checks)
    assert "[LỖI ] muse-bridge" in text and "Telegram" in text


def _ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True)


@pytest.mark.skipif(not HAS_FFMPEG, reason="cần ffmpeg")
def test_qc(tmp_path):
    good = tmp_path / "good.mp4"
    _ff("-f", "lavfi", "-i", "testsrc=size=360x640:rate=24:duration=10", "-f", "lavfi", "-i", "sine=frequency=300:duration=10",
        "-shortest", "-pix_fmt", "yuv420p", str(good))
    assert check_video(good, 360, 640).ok
    r = check_video(good, 1080, 1920)
    assert not r.ok and "khung 360x640" in r.problems[0]
    quiet = tmp_path / "quiet.mp4"
    _ff("-f", "lavfi", "-i", "testsrc=size=360x640:rate=24:duration=10", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
        "-t", "10", "-pix_fmt", "yuv420p", str(quiet))
    assert any("im lặng" in p for p in check_video(quiet, 360, 640).problems)
    mute = tmp_path / "mute.mp4"
    _ff("-f", "lavfi", "-i", "testsrc=size=360x640:rate=24:duration=3", "-pix_fmt", "yuv420p", str(mute))
    probs = check_video(mute, 360, 640).problems
    assert any("thời lượng" in p for p in probs) and "không có tiếng" in probs
    assert check_video(tmp_path / "none.mp4", 360, 640).problems == ["file video không có hoặc quá nhỏ"]


def test_night_alerts_when_machine_not_ready(tmp_path, monkeypatch):
    monkeypatch.setenv("AFF_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AFF_OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("AFF_TELEGRAM_BOT_TOKEN", "t")
    monkeypatch.setenv("AFF_TELEGRAM_CHAT_ID", "1")
    monkeypatch.setenv("AFF_MUSE_BASE_URL", "http://127.0.0.1:9")  # không có muse-bridge
    config.get_settings.cache_clear()
    sent = []
    import backend.reconcile.notify as notify
    from backend.cli import _night

    monkeypatch.setattr(notify, "send_telegram", lambda token, chat, text, client=None: sent.append(text))
    from datetime import date

    with pytest.raises(SystemExit):
        _night(config.get_settings(), date(2026, 12, 2), workers=1)
    assert len(sent) == 1 and "KHÔNG chạy" in sent[0] and "muse-bridge" in sent[0]
    config.get_settings.cache_clear()
