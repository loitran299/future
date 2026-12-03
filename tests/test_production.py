"""Luồng sản xuất video với nhà cung cấp giả; ghép thật bằng ffmpeg (bỏ qua nếu máy không có ffmpeg)."""

import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from backend.compose.video import ComposeOptions, build_ass, plan_segments
from backend.content.script import Script, parse_script, pick_template
from backend.core.models import AffiliateLink, Channel, Product, Video, VideoStatus
from backend.media import generate
from backend.media.ffmpeg import duration, size
from backend.pipeline.planner import plan_day
from backend.pipeline.runner import Providers, run_day

HAS_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")
D = date(2026, 12, 8)
SCRIPT_JSON = {
    "hook": "Nồi chiên này làm mình bỏ luôn chảo dầu!",
    "lines": ["Chiên gà giòn rụm mà không cần một giọt dầu.", "Rửa siêu nhanh, nhỏ gọn cho bếp chật.", "Link ở bình luận ghim nha cả nhà."],
    "caption": "Bếp nhỏ cũng có nồi chiên xịn ✨",
    "hashtags": ["noichien", "#bepnha"],
    "comment": "Mua ở đây nè",
    "scene_prompts": ["slow push-in"],
}


def _ff(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


class FakeLLM:
    def complete(self, messages, json_mode=False):
        assert json_mode and "Nồi chiên" in messages[1]["content"]
        return json.dumps(SCRIPT_JSON, ensure_ascii=False)


class FakeVideo:
    calls = 0

    def generate_video(self, req, out):
        FakeVideo.calls += 1
        _ff("-f", "lavfi", "-i", "testsrc=size=720x1280:rate=24:duration=5", "-pix_fmt", "yuv420p", str(out))


class FakeTTS:
    def synthesize(self, text, out, instructions=""):
        assert "Nồi chiên" in text
        _ff("-f", "lavfi", "-i", "sine=frequency=300:duration=6", "-c:a", "libmp3lame", str(out))


class FakeVLM:
    def __init__(self, score):
        self.score = score

    def ask(self, images, question, json_mode=True):
        assert len(images) == 2
        return json.dumps({"score": self.score, "reason": "ok"})


def test_parse_script_rules():
    sc = parse_script(SCRIPT_JSON, "review", 2)
    assert sc.hashtags == ["#noichien", "#bepnha", "#shopee"]
    assert len(sc.scene_prompts) == 2
    long = dict(SCRIPT_JSON, lines=["một hai ba bốn năm sáu bảy tám chín mười"] * 10)
    assert len(parse_script(long, "review", 1).lines) < 10
    with pytest.raises(ValueError):
        parse_script({"hook": "", "lines": []}, "review", 1)


def test_pick_template_rotates():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(Channel(id=1, code="c1", platform="tiktok"))
        s.add(Product(id=1, url="u", name="n"))
        used = []
        for i in range(1, 7):
            v = Video(id=i, product_id=1, channel_id=1, run_date=date(2026, 12, i))
            v.template = pick_template(s, v).key
            used.append(v.template)
            s.add(v)
            s.commit()
        assert len(set(used)) == 6  # 6 mẫu, 6 video liền nhau không lặp


def test_plan_segments_and_ass():
    segs = plan_segments(["c1.mp4", "c2.mp4"], ["i1.jpg"], 14.0, 5)
    assert [k for k, _, _ in segs][:3] == ["clip", "image", "clip"]
    assert abs(sum(d for _, _, d in segs) - 14.0) < 1e-6
    only_imgs = plan_segments([], ["a.jpg", "b.jpg"], 7.0, 5)
    assert {k for k, _, _ in only_imgs} == {"image"} and all(d >= 1.5 for _, _, d in only_imgs)
    ass = build_ass(Script(**{**SCRIPT_JSON, "template": "review"}), 6.0, 6.8, "Chỉ 199.000đ", ComposeOptions(word_subs=False))
    assert ass.count("Style: Sub") == 1 and "Chỉ 199.000đ" in ass and ass.count("Dialogue:") == 6


@pytest.mark.skipif(not HAS_FFMPEG, reason="cần ffmpeg")
@pytest.mark.parametrize("qc_score,expect_clips", [(8, 1), (3, 0)])
def test_run_day_end_to_end(tmp_path, settings, monkeypatch, qc_score, expect_clips):
    img = tmp_path / "product.jpg"
    _ff("-f", "lavfi", "-i", "color=c=orange:size=800x800", "-frames:v", "1", str(img))
    fake_cdn = httpx.MockTransport(lambda r: httpx.Response(200, content=img.read_bytes()))
    real_download = generate.download_images
    monkeypatch.setattr(generate, "download_images", lambda urls, wd, limit=5, transport=None: real_download(urls, wd, limit, fake_cdn))

    settings = settings.model_copy(update={"ai_clips": 1, "clip_seconds": 3, "video_width": 360, "video_height": 640, "workers": 2})
    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(Product(url="https://shopee.vn/product/1/1", name="Nồi chiên không dầu", price_vnd=199000, commission_rate=0.1,
                      score=5, image_urls="https://cf.shopee.vn/a.jpg"))
        s.add(Channel(code="bep01", platform="tiktok", daily_quota=1))
        s.commit()
        plan_day(s, D, settings)
        link = s.exec(select(AffiliateLink)).one()
        link.short_link = "https://s.shopee.vn/abc"
        s.add(link)
        s.commit()

    counts = run_day(engine, D, settings, lambda: Providers(FakeLLM(), FakeVideo(), FakeTTS(), FakeVLM(qc_score)), log_fn=lambda m: None)
    assert counts == {"queued": 1}
    with Session(engine) as s:
        v = s.exec(select(Video)).one()
        assert v.status == VideoStatus.QUEUED and v.template and v.attempts == 0
    wd = settings.output_dir / "2026-12-08" / "bep01" / f"v{v.id}"
    out = wd / "video.mp4"
    assert size(out) == (360, 640)
    assert abs(duration(out) - 6.8) < 0.3  # giọng 6 giây + 0,8
    assert json.loads((wd / "media.json").read_text())["clips"] == (["clip_1.mp4"] if expect_clips else [])
    assert "https://s.shopee.vn/abc" in (wd / "comment.txt").read_text(encoding="utf-8")
    assert "#shopee" in (wd / "caption.txt").read_text(encoding="utf-8")
    assert (wd / "thumb.jpg").exists() and not (wd / "_parts").exists()


def test_failure_counts_attempts(tmp_path, settings):
    class BadLLM:
        def complete(self, messages, json_mode=False):
            return "không phải json"

    settings = settings.model_copy(update={"max_attempts": 2, "retry_wait_s": 0})
    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(Product(url="u", name="SP", price_vnd=100000, score=1))
        s.add(Channel(code="c1", platform="tiktok", daily_quota=1))
        s.commit()
        plan_day(s, D, settings)
    mk = lambda: Providers(BadLLM(), FakeVideo(), FakeTTS(), None)  # noqa: E731
    # thử lại ngay trong một lần chạy, hết lượt thì failed
    assert run_day(engine, D, settings, mk, log_fn=lambda m: None) == {"failed": 1}
    with Session(engine) as s:
        v = s.exec(select(Video)).one()
        assert "kịch bản" in v.error and v.attempts == 2


def test_transient_error_retried_same_run(tmp_path, settings):
    calls = {"n": 0}

    class FlakyTTS(FakeTTS):
        def synthesize(self, text, out, instructions=""):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("muse-bridge 502 no_audio")
            return super().synthesize(text, out, instructions)

    settings = settings.model_copy(update={"retry_wait_s": 0, "ai_clips": 0})
    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    img = tmp_path / "a.jpg"
    img.write_bytes(b"jpg")  # ảnh trên máy: chỉ cần chép được, không ghép video ở test này
    with Session(engine) as s:
        s.add(Product(url="u", name="Nồi chiên không dầu", price_vnd=100000, score=1, image_urls=str(img)))
        s.add(Channel(code="c1", platform="tiktok", daily_quota=1))
        s.commit()
        plan_day(s, D, settings)
    mk = lambda: Providers(FakeLLM(), FakeVideo(), FlakyTTS(), None)  # noqa: E731
    run_day(engine, D, settings, mk, log_fn=lambda m: None)
    assert calls["n"] == 2  # lỗi giọng lần 1, thử lại ngay và qua
    assert list((settings.output_dir).rglob("media.json"))


def test_migration_adds_columns(tmp_path):
    import sqlite3

    from backend.core.db import init_db

    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE channel (id INTEGER PRIMARY KEY, code VARCHAR, platform VARCHAR)")
    con.execute("INSERT INTO channel (code, platform) VALUES ('c1', 'tiktok')")
    con.commit()
    con.close()
    engine = create_engine(f"sqlite:///{db}")
    init_db(engine)
    with Session(engine) as s:
        ch = s.exec(select(Channel)).one()
        assert ch.voice_style == "" and ch.daily_quota == 2 and ch.enabled is True


def test_step_does_not_hold_write_lock(tmp_path, settings):
    """Trong lúc gọi LLM, kết nối khác vẫn ghi được DB (lỗi thật: video song song bị 'database is locked')."""
    import sqlite3

    db = tmp_path / "db.sqlite"
    engine = create_engine(f"sqlite:///{db}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(Product(url="u", name="Nồi chiên", price_vnd=100000, score=1))
        s.add(Channel(code="c1", platform="tiktok", daily_quota=1))
        s.commit()
        plan_day(s, D, settings)

    class WritingLLM:
        def complete(self, messages, json_mode=False):
            con = sqlite3.connect(db, timeout=0.2)
            con.execute("INSERT INTO muse_usage (kind, ok, status_code, error_code, seconds, note, created_at) "
                        "VALUES ('chat', 1, 200, '', 0, '', '2026-12-01')")
            con.commit()
            con.close()
            return json.dumps(SCRIPT_JSON, ensure_ascii=False)

    counts = run_day(engine, D, settings.model_copy(update={"ai_clips": 0}),
                     lambda: Providers(WritingLLM(), FakeVideo(), FakeTTS(), None), video_ids=None, log_fn=lambda m: None)
    with Session(engine) as s:
        v = s.exec(select(Video)).one()
        assert v.error is None or "kịch bản" not in v.error, v.error
        assert v.template and v.workdir
    assert counts


def test_video_region_block_skips_later_clips(tmp_path):
    from backend.providers.muse import MuseError

    class Blocked:
        calls = 0

        def generate_video(self, req, out):
            Blocked.calls += 1
            raise MuseError(502, "no_video", "Video generation isn't available for this account in your country or region")

    class SilentTTS:
        def synthesize(self, text, out, instructions=""):
            out.write_bytes(b"mp3")

    img = tmp_path / "a.jpg"
    img.write_bytes(b"jpg")
    script = Script(hook="h", lines=["a"], caption="c", hashtags=[], comment="", scene_prompts=["p"], template="pov")
    generate.reset_video_block()
    m1 = generate.make_media(script, [str(img)], tmp_path / "v1", Blocked(), SilentTTS(), None,
                             ai_clips=2, clip_seconds=3, qc_min_score=6, voice_style="")
    m2 = generate.make_media(script, [str(img)], tmp_path / "v2", Blocked(), SilentTTS(), None,
                             ai_clips=2, clip_seconds=3, qc_min_score=6, voice_style="")
    generate.reset_video_block()
    assert Blocked.calls == 1  # gặp lỗi khu vực một lần thì bỏ clip AI cho phần còn lại
    assert not m1.clips and not m2.clips and "bỏ qua" in m2.rejected[0]["reason"]
