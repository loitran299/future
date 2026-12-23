"""Trang Vận hành: kênh, vi phạm, nhập sản phẩm, việc nền; cùng ngày sale, khóa chạy, nhạc theo tâm trạng."""

import importlib
import shutil
import subprocess
import threading
from datetime import date, timedelta

import pytest
from sqlmodel import Session, select

from backend.app.jobs import JobBusy, JobRunner
from backend.channels.service import ChannelError, add_violation, resume_channel, save_channel
from backend.compose.video import ComposeOptions, compose, pick_music
from backend.content.script import Script, build_messages
from backend.content.templates import MULTI_TEMPLATES, TEMPLATES
from backend.core import config
from backend.core.models import Channel, Product, Video, VideoStatus
from backend.media.generate import Media
from backend.ops.lock import BusyError, run_lock
from backend.pipeline.campaign import next_sale, script_note
from backend.pipeline.planner import effective_quota
from backend.pipeline.runner import Gates, Providers, process_video
from backend.reconcile.report import totals

D = date(2026, 12, 8)


def test_violation_slows_and_pauses_channel(ses, settings):
    save_channel(ses, "bep01", platform="tiktok", daily_quota=2, started_on=date(2026, 1, 1))
    ch = add_violation(ses, settings, "bep01", "gỡ video", "thiếu nhãn AI", pause_days=3, on=D)
    quota = lambda n: effective_quota(ch, D + timedelta(days=n), settings)  # noqa: E731
    assert [quota(0), quota(3), quota(4), quota(17), quota(18)] == [0, 0, 1, 1, 2]
    assert effective_quota(resume_channel(ses, "bep01"), D, settings) == 2
    for bad in (lambda: add_violation(ses, settings, "khongco", "gỡ video"), lambda: add_violation(ses, settings, "bep01", "lạ"),
                lambda: save_channel(ses, "Bếp", platform="tiktok"), lambda: save_channel(ses, "moi01"),
                lambda: save_channel(ses, "bep01", post_hours="tối"), lambda: save_channel(ses, "bep01", daily_quota=99)):
        with pytest.raises(ChannelError):
            bad()


def test_sale_calendar_and_prompt():
    assert (next_sale(date(2026, 12, 23)).name, next_sale(date(2026, 12, 26)).name) == ("25.12", "1.1")
    assert "12.12" in script_note(date(2026, 12, 9), 3) and "hôm nay" in script_note(date(2026, 12, 12), 3)
    assert script_note(date(2026, 12, 8), 3) == "" and script_note(date(2026, 12, 12), 0) == ""
    msg = build_messages(Product(url="u", name="Dao"), Channel(code="c1", platform="tiktok"), TEMPLATES[0], 1, sale_note="Sắp sale 12.12")
    assert "Sắp sale 12.12" in msg[1]["content"]


def test_run_lock_blocks_second_run(tmp_path):
    with run_lock(tmp_path):
        with pytest.raises(BusyError):
            with run_lock(tmp_path):
                pass
    with run_lock(tmp_path):
        pass


def test_stop_keeps_video_step(ses, settings):
    ses.add_all([Channel(code="c1", platform="tiktok"), Product(url="u", name="SP")])
    ses.commit()
    ses.add(Video(product_id=1, channel_id=1, run_date=D))
    ses.commit()
    st = process_video(ses.get_bind(), 1, settings, Providers(None, None, None, None), lambda m: None, Gates(muse=threading.Semaphore(1), should_stop=lambda: True))
    ses.expire_all()
    assert st == VideoStatus.PLANNED and ses.get(Video, 1).attempts == 0


def test_job_runner():
    jobs, go = JobRunner(), threading.Event()
    jobs.start("a", lambda say, stop: (say("chào"), go.wait(5)))
    with pytest.raises(JobBusy):
        jobs.start("b", lambda say, stop: None)
    jobs.stop()
    go.set()
    jobs.thread.join(5)
    assert jobs.snapshot()["state"] == "stopped" and "chào" in jobs.snapshot()["log"][0]

    def boom(say, stop):
        raise RuntimeError("hỏng")

    jobs.start("c", boom)
    jobs.thread.join(5)
    assert jobs.snapshot()["state"] == "failed" and "hỏng" in jobs.snapshot()["log"][-1]


def test_after_tax_estimate(ses):
    from backend.core.models import Commission

    ses.add(Commission(order_id="a", commission_vnd=100_000))
    ses.commit()
    assert totals(ses, tax_rate=0.1)["net_vnd"] == 90_000


def test_music_by_mood(tmp_path):
    assert {t.mood for t in [*TEMPLATES, *MULTI_TEMPLATES]} == {"vui", "nhe", "sang", "soi"}
    for name in ("vui/a.mp3", "nhe/b.mp3"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(b"")
    assert pick_music(tmp_path, 1, "nhe").name == "b.mp3"
    assert pick_music(tmp_path, 1, "soi") is not None  # chưa có thư mục đó thì vẫn có nhạc
    (tmp_path / "c.mp3").write_bytes(b"")
    assert pick_music(tmp_path, 1, "soi").name == "c.mp3"


def test_env_example_is_valid():
    """Chép .env.example thành .env thì chạy được, ô nhạc trống nghĩa là không có nhạc."""
    s = config.Settings(_env_file=".env.example")
    assert s.music_dir is None and not s.shopee_ready and s.render_concurrency == 2


def _volume(path, start, seconds) -> float:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(seconds), "-i", str(path), "-af", "highpass=f=2000,volumedetect", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return float(err.split("mean_volume:")[1].split("dB")[0])


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_music_ducks_under_voice(tmp_path):
    def ff(*a):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True)

    # giọng 200 Hz kêu 3 giây rồi im 3 giây; nhạc 4 kHz đều, khác tần số lấy mẫu với giọng
    ff("-f", "lavfi", "-i", "sine=frequency=200:duration=3:sample_rate=24000", "-af", "volume=4,apad=pad_dur=3", str(tmp_path / "voice.mp3"))
    ff("-f", "lavfi", "-i", "sine=frequency=4000:duration=2:sample_rate=44100", str(tmp_path / "music.mp3"))
    ff("-f", "lavfi", "-i", "color=c=orange:size=200x200", "-frames:v", "1", str(tmp_path / "img_1.jpg"))
    script = Script(hook="Chào", lines=["Một hai ba."], caption="c")
    out = compose(tmp_path, script, Media(images=["img_1.jpg"], voice="voice.mp3"), 1000, ComposeOptions(width=180, height=640, music=tmp_path / "music.mp3", music_volume=0.5))
    assert _volume(out, 4.5, 1) - _volume(out, 1, 1.5) > 4  # hết giọng thì nhạc to lên rõ


def test_ops_api(tmp_path, monkeypatch):
    monkeypatch.setenv("AFF_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AFF_OUTPUT_DIR", str(tmp_path / "out"))
    config.get_settings.cache_clear()
    from fastapi.testclient import TestClient

    import backend.app.main as m

    importlib.reload(m)
    today = date.today().isoformat()
    with TestClient(m.app) as c:
        assert "Vận hành" in c.get("/ops").text
        assert c.post("/api/ops/channels", json={"code": "bep01", "platform": "tiktok", "niche": "Bếp", "daily_quota": 1}).json() == {"code": "bep01"}
        assert c.post("/api/ops/channels", json={"code": "Sai Mã", "platform": "tiktok"}).status_code == 400
        csv = "\ufefftên,link,giá,hoa hồng,đã bán,ngành\nDao,https://shopee.vn/product/1/2,150000,10%,900,Bếp\n"
        assert c.post("/api/ops/products", json={"csv": csv}).json()["added"] == 1
        assert c.post("/api/ops/products", json={"csv": "a,b\n1,2\n"}).status_code == 400
        assert c.post("/api/ops/job/hunt", json={"day": today}).status_code == 400  # chưa có Open API
        assert c.post("/api/ops/job/xoa", json={"day": today}).status_code == 404
        assert c.post("/api/ops/job/night", json={"day": "2020-01-01"}).status_code == 400
        assert c.post("/api/ops/job/plan", json={"day": today}, headers={"Origin": "https://trang-la.com"}).status_code == 403
        assert c.post("/api/ops/job/plan", json={"day": today}, headers={"Origin": "http://testserver"}).status_code == 200
        for _ in range(100):
            job = c.get("/api/ops/job").json()
            if job["state"] != "running":
                break
            threading.Event().wait(0.05)
        assert job["state"] == "done" and any("1 video mới" in x for x in job["log"])
        assert c.post("/api/ops/channels/bep01/violations", json={"kind": "nhắc nhở", "pause_days": 2}).status_code == 200
        o = c.get("/api/ops").json()
        assert o["summary"] == {"bep01": {"planned": 1}} and o["channels"][0]["quota_day"] == 0 and o["violations"][0]["kind"] == "nhắc nhở"
        assert "hunt" not in o["options"]["jobs"] and o["products"]["usable"] == 1
        assert {x["level"] for x in c.get("/api/ops/doctor").json()} >= {"ok"}
    with Session(m.engine) as s:
        assert s.exec(select(Channel)).one().paused_until
    config.get_settings.cache_clear()
