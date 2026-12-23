"""Video nhiều sản phẩm: planner gộp sản phẩm cùng ngành, file link nhiều dòng cùng subid, hàng chờ cần đủ link."""

import json
from datetime import date

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from backend.content.script import build_messages, video_extras
from backend.content.templates import MULTI_TEMPLATES
from backend.core.models import AffiliateLink, Channel, Product, Video, VideoItem, VideoStatus
from backend.links.files import export_daily_links, export_to_convert, import_short_links
from backend.pipeline.planner import plan_day
from backend.pipeline.runner import _image_urls, _multi_price, queue_ready
from backend.review.service import list_day

D = date(2026, 12, 21)


def _engine():
    e = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(e)
    return e


def _products(s: Session, n: int, category="Bếp"):
    for i in range(n):
        s.add(Product(url=f"https://shopee.vn/product/9/{i}", name=f"Món {i}", price_vnd=100000 + i * 1000, score=100 - i,
                      category=category, image_urls=f"a{i}.jpg\nb{i}.jpg"))
    s.commit()


def test_planner_makes_multi_video(settings):
    e = _engine()
    s2 = settings.model_copy(update={"multi_every": 2, "multi_count": 3})
    with Session(e) as s:
        s.add(Channel(code="bep01", platform="tiktok", daily_quota=3, started_on=date(2026, 1, 1)))
        s.commit()
        _products(s, 8)
        plan = plan_day(s, D, s2)
        vids = s.exec(select(Video).order_by(Video.id)).all()
        assert plan.total == 3 and [v.kind for v in vids] == ["single", "multi", "single"]
        extras = video_extras(s, vids[1].id)
        assert [p.name for p in extras] == ["Món 2", "Món 3"]  # cùng ngành, chưa dùng trong ngày
        used = {v.product_id for v in vids} | {p.id for p in extras}
        assert len(used) == 5  # không lặp sản phẩm trong ngày


def test_multi_falls_back_to_single_when_not_enough(settings):
    e = _engine()
    s2 = settings.model_copy(update={"multi_every": 1, "multi_count": 3})
    with Session(e) as s:
        s.add(Channel(code="bep01", platform="tiktok", daily_quota=1))
        s.commit()
        _products(s, 1)
        _products_other = Product(url="https://shopee.vn/product/8/1", name="Khác", price_vnd=100000, score=1, category="Thời trang")
        s.add(_products_other)
        s.commit()
        plan_day(s, D, s2)
        assert s.exec(select(Video)).one().kind == "single"


def test_links_and_queue_for_multi(settings):
    e = _engine()
    s2 = settings.model_copy(update={"multi_every": 1, "multi_count": 3})
    with Session(e) as s:
        s.add(Channel(code="bep01", platform="facebook", daily_quota=1))
        s.commit()
        _products(s, 3)
        plan_day(s, D, s2)
        v = s.exec(select(Video)).one()
        conv = export_to_convert(s, D, settings.output_dir)
        rows = conv.read_text(encoding="utf-8-sig").strip().splitlines()[1:]
        assert len(rows) == 3 and all(r.startswith(f"bep01_20261221_v{v.id},") for r in rows)
        # nhập link cho món chính và món 1, thiếu món 2
        sub = f"bep01_20261221_v{v.id}"
        n, missing = import_short_links(s, f"subid,product_url,short_link\n{sub},https://shopee.vn/product/9/0?x=1,https://s.shopee.vn/m0\n{sub},https://shopee.vn/product/9/1,https://s.shopee.vn/m1\n")
        assert (n, missing) == (2, [])
        v.status, v.workdir = VideoStatus.COMPOSED, "d/v1"
        s.add(v)
        s.commit()
        wd = settings.output_dir / "d/v1"
        wd.mkdir(parents=True)
        (wd / "script.json").write_text(json.dumps({"hook": "h", "lines": ["a"], "caption": "c", "hashtags": [], "comment": "Mua nè", "scene_prompts": []}), encoding="utf-8")
    assert queue_ready(e, D, settings) == 0  # còn thiếu link món 2
    with Session(e) as s:
        import_short_links(s, f"subid,product_url,short_link\n{sub},https://shopee.vn/product/9/2,https://s.shopee.vn/m2\n")
        assert all(it.short_link for it in s.exec(select(VideoItem)))
        assert export_daily_links(s, D, settings.output_dir).read_text(encoding="utf-8-sig").count(sub) == 3
    assert queue_ready(e, D, settings) == 1
    assert (wd / "comment.txt").read_text(encoding="utf-8") == "Mua nè\n1. Món 0: https://s.shopee.vn/m0\n2. Món 1: https://s.shopee.vn/m1\n3. Món 2: https://s.shopee.vn/m2\n"
    with Session(e) as s:
        it = list_day(s, settings, D)[0]
        assert it["n_products"] == 3 and it["product"] == "Món 0 · Món 1 · Món 2"


def test_prompt_images_price():
    ps = [Product(url="u", name=f"Món {i}", price_vnd=p, image_urls=f"a{i}\nb{i}") for i, p in enumerate([200000, 99000, 0])]
    msgs = build_messages(ps[0], Channel(code="bep01", platform="tiktok"), MULTI_TEMPLATES[0], 2, ps[1:])
    body = msgs[1]["content"]
    assert "3 sản phẩm" in body and "Món 1: Tên sản phẩm: Món 0" in body and "Top 3" in body and "{n}" not in body
    assert _image_urls(ps[0], ps[1:]) == ["a0", "a1", "a2", "b0", "b1", "b2"]
    assert _multi_price(ps[0], ps[1:]) == "3 món chỉ từ 99.000đ"
