"""Đối soát: nhập báo cáo đơn hàng, khớp subid, báo cáo, điểm sản phẩm, planner ưu tiên sản phẩm ra đơn."""

import importlib
from datetime import date

import httpx
import pytest
from sqlmodel import Session, select

from backend.core import config
from backend.core.models import AffiliateLink, Channel, Commission, CommissionStatus, Product, Video, VideoStatus
from backend.pipeline.planner import plan_day
from backend.reconcile.importer import import_commissions, map_status, parse_money
from backend.reconcile.notify import send_telegram
from backend.sourcing.scoring import score_product
from backend.reconcile.report import apply_feedback, breakdown, text_report, totals

D = date(2026, 12, 15)
HEADER = "ID đơn hàng,Trạng thái đặt hàng,Thời Gian Đặt Hàng,Item id,ID Model,Tên Item,Giá(₫),Số lượng,Hoa hồng ròng tiếp thị liên kết(₫),Sub_id1,Sub_id2\n"


def _seed(s: Session):
    ch = Channel(code="bep01", platform="tiktok", niche="bếp")
    ch2 = Channel(code="nha02", platform="facebook")
    p1 = Product(url="https://shopee.vn/product/1/1", name="Nồi chiên", price_vnd=200000, commission_rate=0.1, sold=100, category="Bếp")
    p2 = Product(url="https://shopee.vn/product/1/2", name="Dao", price_vnd=100000, commission_rate=0.1, sold=100, category="Bếp")
    s.add_all([ch, ch2, p1, p2])
    s.commit()
    vids = []
    for pr, c, tpl in ((p1, ch, "review"), (p2, ch, "tips"), (p1, ch2, "compare")):
        v = Video(product_id=pr.id, channel_id=c.id, run_date=D, status=VideoStatus.POSTED, template=tpl)
        s.add(v)
        s.commit()
        s.add(AffiliateLink(video_id=v.id, product_id=pr.id, subid=f"{c.code}_20261215_v{v.id}"))
        vids.append(v)
    s.commit()
    return vids


def _csv(*rows: str) -> str:
    return HEADER + "".join(r + "\n" for r in rows)


def test_parse_helpers():
    assert [parse_money(x) for x in ("12.345₫", "1,234.56", "", "99.000")] == [12345, 1235, 0, 99000]
    assert map_status("Đã hủy") == CommissionStatus.CANCELLED
    assert map_status("Hoàn thành") == CommissionStatus.COMPLETED
    assert map_status("Đang chờ xử lý") == CommissionStatus.PENDING


def test_import_report_feedback(ses, settings):
    v1, v2, v3 = _seed(ses)
    text = _csv(
        "A1,Đang chờ xử lý,2026-12-16 10:00:00,11,1,Nồi chiên,200.000,1,20.000,bep01_20261215_v1,",
        "A1,Đang chờ xử lý,2026-12-16 10:00:00,12,,Thìa,10.000,2,500,bep01_20261215_v1,",  # cùng đơn, sản phẩm khác
        "B2,Hoàn thành,16/12/2026 11:00,11,1,Nồi chiên,200.000,1,20.000,,nha02_20261215_v3-x-y",  # subid gộp
        "C3,Đã hủy,2026-12-16 12:00:00,21,,Dao,100.000,1,10.000,bep01_20261215_v2,",
        "D4,Hoàn thành,2026-12-16 12:00:00,99,,Khác,50.000,1,3.000,kenhla_20261215_v99,",
        "E5,Hoàn thành,2026-12-16 12:00:00,98,,Khác,50.000,1,1.000,,",
    )
    res = import_commissions(ses, text)
    assert (res.rows, res.added, res.matched, res.unmatched_subids) == (6, 6, 4, ["kenhla_20261215_v99"])
    c = ses.exec(select(Commission).where(Commission.order_id == "B2")).one()
    assert c.video_id == v3.id and c.channel_code == "nha02" and c.order_value_vnd == 200000

    t = totals(ses)
    assert t["orders"] == 4 and t["cancelled"] == 1
    assert t["commission_vnd"] == 20000 + 500 + 20000 + 3000 + 1000
    assert t["confirmed_vnd"] == 24000 and t["unmatched_vnd"] == 4000

    by_ch = {r["key"]: r for r in breakdown(ses, "channel")}
    assert by_ch["bep01"]["commission_vnd"] == 20500 and by_ch["bep01"]["orders"] == 1 and by_ch["bep01"]["posted"] == 2
    assert by_ch["bep01"]["per_posted_vnd"] == 10250 and by_ch["nha02"]["confirmed_vnd"] == 20000
    assert [r["key"] for r in breakdown(ses, "template")][:2] == ["review", "compare"]
    assert all("Dao" not in r["key"] for r in breakdown(ses, "video"))  # video chỉ có đơn huỷ thì không liệt kê
    with pytest.raises(ValueError):
        breakdown(ses, "abc")

    p1 = ses.get(Product, v1.product_id)
    before = score_product(p1.price_vnd, p1.commission_rate, p1.sold, p1.rating, settings)
    assert apply_feedback(ses, settings) == 1
    ses.refresh(p1)
    assert p1.orders == 2 and p1.commission_earned_vnd == 40500 and p1.score == pytest.approx(before + 40.5, abs=0.01)

    # nhập lại báo cáo mới hơn: đơn A1 bị huỷ, không thêm dòng mới
    res = import_commissions(ses, _csv("A1,Đã hủy,2026-12-16 10:00:00,11,1,Nồi chiên,200.000,1,20.000,bep01_20261215_v1,"))
    assert (res.added, res.updated) == (0, 1)
    assert totals(ses)["commission_vnd"] == 500 + 20000 + 3000 + 1000
    assert "Theo channel" in text_report(ses, date(2026, 12, 1))
    assert totals(ses, date(2027, 1, 1))["orders"] == 0  # lọc theo ngày đặt


def test_import_requires_columns(ses):
    with pytest.raises(ValueError):
        import_commissions(ses, "a,b\n1,2\n")


def test_planner_reuses_winners_sooner(ses, settings):
    _seed(ses)
    for p in ses.exec(select(Product)):
        p.score, p.last_used_on = 10, date(2026, 12, 10)
        p.orders = 1 if p.name == "Nồi chiên" else 0
        ses.add(p)
    ses.commit()
    plan = plan_day(ses, date(2026, 12, 14), settings)  # 4 ngày sau: chỉ sản phẩm đã ra đơn được làm lại
    made = ses.exec(select(Video).where(Video.run_date == date(2026, 12, 14))).all()
    assert plan.total == 1 and ses.get(Product, made[0].product_id).name == "Nồi chiên"


def test_send_telegram():
    seen = {}

    def handler(req):
        seen["url"], seen["body"] = str(req.url), req.content.decode()
        return httpx.Response(200, json={"ok": True})

    send_telegram("T0K", "42", "xin chào", client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert seen["url"].endswith("/botT0K/sendMessage") and '"chat_id":"42"' in seen["body"].replace(" ", "")
    with pytest.raises(RuntimeError):
        send_telegram("T", "1", "x", client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401, text="bad"))))


def test_api_and_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AFF_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AFF_OUTPUT_DIR", str(tmp_path / "out"))
    config.get_settings.cache_clear()
    from fastapi.testclient import TestClient

    import backend.app.main as m
    from backend.cli import main

    importlib.reload(m)
    with TestClient(m.app) as c:
        with Session(m.engine) as s:
            _seed(s)
        text = _csv("A1,Hoàn thành,2026-12-16 10:00:00,11,1,Nồi chiên,200.000,1,20.000,bep01_20261215_v1,")
        r = c.post("/api/commissions", json={"csv": text}).json()
        assert r["matched"] == 1 and r["products_with_orders"] == 1
        assert c.post("/api/commissions", json={"csv": "a\n1\n"}).status_code == 400
        rep = c.get("/api/report?days=0&by=channel").json()
        assert rep["totals"]["commission_vnd"] == 20000 and rep["rows"][0]["key"] == "bep01"
        assert c.get("/api/report?by=xyz").status_code == 400
        assert "Báo cáo hoa hồng" in c.get("/report").text
    f = tmp_path / "orders.csv"
    f.write_text(text, encoding="utf-8-sig")
    main(["import-commissions", str(f)])
    main(["report", "--days", "0", "--by", "video"])
    out = capsys.readouterr().out
    assert "cập nhật 1" in out and "20.000đ từ 1 đơn" in out
    with pytest.raises(SystemExit):
        main(["report", "--telegram"])  # chưa cấu hình
    config.get_settings.cache_clear()


def test_breakdown_by_hook(ses):
    v1, v2, v3 = _seed(ses)
    v1.hook_pattern = "price"
    ses.add(v1)
    ses.commit()
    import_commissions(ses, _csv("A1,Hoàn thành,2026-12-16 10:00:00,11,1,Nồi chiên,200.000,1,20.000,bep01_20261215_v1,"))
    rows = breakdown(ses, "hook")
    assert rows[0]["key"] == "price" and rows[0]["commission_vnd"] == 20000
