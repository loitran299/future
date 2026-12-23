"""Duyệt/đăng: service, API cho UI, đưa video vào hàng chờ sau khi nhập link, lệnh chạy đêm."""

import importlib
import json
from datetime import date

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from backend.core import config
from backend.core.models import AffiliateLink, Channel, Post, Product, Video, VideoStatus
from backend.pipeline.runner import queue_ready
from backend.review import service
from backend.review.service import ReviewError

D = date(2026, 12, 15)
SCRIPT = {"hook": "h", "lines": ["a"], "caption": "Caption hay", "hashtags": ["#bep"], "comment": "Mua ở đây nè", "scene_prompts": []}


def _seed(s: Session, settings, status=VideoStatus.COMPOSED, short_link="https://s.shopee.vn/abc") -> Video:
    ch = Channel(code="bep01", platform="tiktok")
    pr = Product(url="https://shopee.vn/product/1/2", name="Nồi chiên", price_vnd=199000)
    s.add(ch)
    s.add(pr)
    s.commit()
    v = Video(product_id=pr.id, channel_id=ch.id, run_date=D, status=status, template="review", workdir="2026-12-15/bep01/v1")
    s.add(v)
    s.commit()
    s.add(AffiliateLink(video_id=v.id, product_id=pr.id, subid="bep01_20261215_v1", short_link=short_link))
    s.commit()
    wd = settings.output_dir / v.workdir
    wd.mkdir(parents=True)
    (wd / "script.json").write_text(json.dumps(SCRIPT, ensure_ascii=False), encoding="utf-8")
    (wd / "caption.txt").write_text("Caption hay\n\n#bep\n", encoding="utf-8")
    (wd / "video.mp4").write_bytes(b"\x00" * 10)
    return v


@pytest.fixture
def engine():
    e = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(e)
    return e


def test_queue_ready_needs_short_link(engine, settings):
    with Session(engine) as s:
        v = _seed(s, settings, short_link="")
        vid = v.id
    assert queue_ready(engine, D, settings) == 0
    with Session(engine) as s:
        s.exec(select(AffiliateLink)).one().short_link = "https://s.shopee.vn/x"
        s.commit()
    assert queue_ready(engine, D, settings) == 1
    with Session(engine) as s:
        assert s.get(Video, vid).status == VideoStatus.QUEUED
    wd = settings.output_dir / "2026-12-15/bep01/v1"
    assert (wd / "comment.txt").read_text(encoding="utf-8") == "Mua ở đây nè\nhttps://s.shopee.vn/x\n"


def test_review_flow(ses, settings):
    v = _seed(ses, settings, status=VideoStatus.QUEUED)
    (settings.output_dir / v.workdir / "comment.txt").write_text("Mua ở đây nè\nhttps://s.shopee.vn/abc\n", encoding="utf-8")
    item = service.list_day(ses, settings, D)[0]
    assert item["caption"].startswith("Caption hay") and item["has_video"] and "s.shopee.vn" in item["comment"]
    assert service.list_day(ses, settings, D, "khac") == []

    with pytest.raises(ReviewError):
        service.reject(ses, v.id, "  ")
    assert service.reject(ses, v.id, "giọng lỗi").reject_reason == "giọng lỗi"
    with pytest.raises(ReviewError):
        service.mark_posted(ses, v.id, "https://tiktok.com/@a/video/1")  # đã bỏ thì không đăng
    assert service.approve(ses, v.id).reject_reason == ""
    with pytest.raises(ReviewError):
        service.set_comment_pinned(ses, v.id)  # chưa có URL bài
    with pytest.raises(ReviewError):
        service.mark_posted(ses, v.id, "tiktok.com/abc")
    with pytest.raises(ReviewError, match="nhãn AI"):
        service.mark_posted(ses, v.id, "https://tiktok.com/@a/video/1")
    service.mark_posted(ses, v.id, "https://tiktok.com/@a/video/1", ai_labeled=True)
    service.mark_posted(ses, v.id, "https://tiktok.com/@a/video/2")  # sửa URL, không tạo bài thứ hai
    assert service.set_comment_pinned(ses, v.id).comment_pinned
    posts = ses.exec(select(Post)).all()
    assert len(posts) == 1 and posts[0].url.endswith("/2")
    assert ses.get(Video, v.id).status == VideoStatus.POSTED
    assert service.day_summary(ses, D) == {"bep01": {"posted": 1}}
    with pytest.raises(ReviewError):
        service.approve(ses, v.id)  # đã đăng


def test_media_file_whitelist(ses, settings):
    v = _seed(ses, settings)
    assert service.media_file(ses, settings, v.id, "video.mp4").name == "video.mp4"
    for bad in ("script.json", "../video.mp4"):
        with pytest.raises(ReviewError):
            service.media_file(ses, settings, v.id, bad)
    with pytest.raises(ReviewError):
        service.media_file(ses, settings, v.id, "thumb.jpg")  # chưa có file


def test_api_review(tmp_path, monkeypatch):
    monkeypatch.setenv("AFF_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AFF_OUTPUT_DIR", str(tmp_path / "out"))
    config.get_settings.cache_clear()
    from fastapi.testclient import TestClient

    import backend.app.main as m

    importlib.reload(m)
    with TestClient(m.app) as c:
        with Session(m.engine) as s:
            vid = _seed(s, config.get_settings(), short_link="").id
        assert "Duyệt và đăng video" in c.get("/").text
        assert c.get("/api/days/2026-12-15/links-to-convert").text.count("bep01_20261215_v1") == 1
        r = c.post("/api/days/2026-12-15/links", json={"csv": "subid,short_link\nbep01_20261215_v1,https://s.shopee.vn/q\nkhong_co,https://s.shopee.vn/z\n"})
        assert r.json() == {"updated": 1, "missing": ["khong_co"], "queued": 1}
        assert c.post("/api/days/2026-12-15/links", json={"csv": "a,b\n1,2\n"}).status_code == 400
        data = c.get("/api/review/2026-12-15").json()
        assert data["videos"][0]["status"] == "queued" and data["reasons"]
        assert c.post(f"/api/videos/{vid}/approve").json() == {"status": "approved"}
        assert c.post(f"/api/videos/{vid}/posted", json={"url": "nope"}).status_code == 400
        assert c.post(f"/api/videos/{vid}/posted", json={"url": "https://fb.com/p/1", "ai_labeled": True}).json()["status"] == "posted"
        assert c.post(f"/api/videos/{vid}/pinned", json={"pinned": True}).json() == {"comment_pinned": True}
        r = c.get(f"/api/videos/{vid}/file/video.mp4?download=1")
        assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
        assert c.get(f"/api/videos/{vid}/file/script.json").status_code == 400
        assert c.post("/api/videos/999/approve").status_code == 400
    config.get_settings.cache_clear()


def test_night_command(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AFF_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AFF_OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("AFF_RETRY_WAIT_S", "0")
    config.get_settings.cache_clear()
    from backend.cli import _night, main
    from backend.pipeline.runner import Providers

    class Down:
        def complete(self, messages, json_mode=False):
            raise RuntimeError("muse-bridge chưa chạy")

    csv = tmp_path / "sp.csv"
    csv.write_text("name,link,price,commission,sold,category\nDao,https://shopee.vn/product/1/2,150000,10%,900,Bếp\n", encoding="utf-8")
    main(["import-products", str(csv)])
    main(["channel-add", "bep01", "tiktok", "--quota", "1"])
    counts = _night(config.get_settings(), D, workers=1, make_providers=lambda: Providers(llm=Down(), video=None, tts=None, vlm=None), check=False)
    out = capsys.readouterr().out
    assert counts == {"failed": 1}  # thử lại ngay trong đêm, hết lượt thì failed
    assert "1 video mới" in out and "muse-bridge chưa chạy" in out and "(lần 3)" in out and "bep01: failed 1" in out
    config.get_settings.cache_clear()
