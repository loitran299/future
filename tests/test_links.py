from datetime import date

import pytest
from sqlmodel import select

from backend.core.models import AffiliateLink, Channel, Product, Video, VideoStatus
from backend.links.files import export_daily_links, export_to_convert, import_short_links
from backend.links.subid import make_subid, parse_subid
from backend.pipeline.planner import plan_day

D = date(2026, 12, 1)


def test_subid_roundtrip():
    s = make_subid("bep01", D, 42)
    assert s == "bep01_20261201_v42"
    assert parse_subid(s) == ("bep01", D, 42)
    assert parse_subid("xx") is None
    with pytest.raises(ValueError):
        make_subid("Bếp 1", D, 1)


def _seed(ses):
    for i in range(6):
        cat = "Nhà cửa & Đời sống" if i < 4 else "Điện thoại"
        ses.add(Product(url=f"https://shopee.vn/product/1/{i}", name=f"SP{i}", price_vnd=100000, commission_rate=0.1, category=cat, score=10 - i))
    # Kênh đã qua thời gian nuôi trước ngày D, để kết quả không phụ thuộc ngày chạy test.
    old = date(2026, 10, 1)
    ses.add(Channel(code="bep01", platform="tiktok", niche="nhà cửa", daily_quota=3, started_on=old))
    ses.add(Channel(code="tong01", platform="shopee_video", daily_quota=5, started_on=old))
    ses.add(Channel(code="off01", platform="facebook", daily_quota=5, enabled=False, started_on=old))
    ses.commit()


def test_plan_day_rules(ses, settings):
    settings = settings.model_copy(update={"multi_every": 0})  # chỉ kiểm tra quy tắc chọn sản phẩm (video nhiều SP: test_multi.py)
    _seed(ses)
    plan = plan_day(ses, D, settings)
    assert plan.created == {"bep01": 3, "tong01": 3}
    assert plan.short == {"tong01": 2}
    vids = ses.exec(select(Video)).all()
    assert len({v.product_id for v in vids}) == len(vids)  # không lặp sản phẩm trong ngày
    bep = ses.exec(select(Channel).where(Channel.code == "bep01")).one()
    for v in vids:
        if v.channel_id == bep.id:
            assert "Nhà cửa" in ses.get(Product, v.product_id).category
    # chạy lại cùng ngày không tạo thêm
    assert plan_day(ses, D, settings).total == 0
    # ngày hôm sau: sản phẩm vừa dùng bị bỏ (reuse_after_days=14), hết hàng phù hợp
    assert plan_day(ses, date(2026, 12, 2), settings).total == 0
    # sau 15 ngày dùng lại được
    assert plan_day(ses, date(2026, 12, 16), settings).total == 6


def test_export_import_links(ses, settings, tmp_path):
    _seed(ses)
    plan_day(ses, D, settings)
    conv = export_to_convert(ses, D, tmp_path)
    lines = conv.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0].startswith("subid,product_url") and len(lines) == 7
    first = lines[1].split(",")[0]
    n, missing = import_short_links(ses, f"Sub_id,Short Link\n{first},https://s.shopee.vn/abc\nnope_20261201_v9,https://s.shopee.vn/x\n")
    assert (n, missing) == (1, ["nope_20261201_v9"])
    link = ses.exec(select(AffiliateLink).where(AffiliateLink.subid == first)).one()
    assert link.short_link == "https://s.shopee.vn/abc"
    assert ses.get(Video, link.video_id).status == VideoStatus.LINK_READY
    assert len(export_to_convert(ses, D, tmp_path).read_text(encoding="utf-8-sig").splitlines()) == 6
    daily = export_daily_links(ses, D, tmp_path).read_text(encoding="utf-8-sig")
    assert "https://s.shopee.vn/abc" in daily and daily.count("\n") == 7
