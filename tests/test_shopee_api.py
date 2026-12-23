"""Shopee Open API với máy chủ giả: chữ ký, săn sản phẩm, short link, kéo hoa hồng, chạy đêm trọn luồng."""

import json
import re
from datetime import date

import httpx
import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from backend.core.models import AffiliateLink, Channel, Commission, CommissionStatus, Product, Video, VideoItem, VideoStatus
from backend.links.auto import create_short_links
from backend.links.files import export_to_convert, import_short_links
from backend.links.subid import normalize_subid
from backend.pipeline.night import run_night
from backend.pipeline.planner import plan_day
from backend.pipeline.runner import Providers
from backend.reconcile.importer import import_commissions
from backend.reconcile.sync import sync_commissions
from backend.shopee.client import ShopeeClient, ShopeeError, sign
from backend.sourcing.openapi_source import channel_searches, hunt_products

D = date(2026, 12, 8)


class FakeShopee:
    """Trả lời giống Open API; ghi lại câu hỏi và kiểm tra chữ ký từng lần gọi."""

    def __init__(self):
        self.queries: list[str] = []
        self.limited = 0  # số lần đầu trả lỗi giới hạn tốc độ
        self.fail_links = False
        self.conversions: list[list[dict]] = [[]]

    def __call__(self, req: httpx.Request) -> httpx.Response:
        body = req.content.decode()
        m = re.fullmatch(r"SHA256 Credential=(\w+), Timestamp=(\d+), Signature=(\w+)", req.headers["authorization"])
        assert m and m.group(3) == sign("app", "bimat", int(m.group(2)), body)
        q = json.loads(body)["query"]
        self.queries.append(q)
        if self.limited:
            self.limited -= 1
            return self.error(10030, "rate limit")
        if "productOfferV2" in q:
            kw = re.search(r'keyword: "([^"]*)"', q)
            n = 1 if "sortType: 2" in q else 2
            nodes = [self.product(n, kw.group(1) if kw else "hot"), self.product(50, "ế", sales=3), self.product(51, "đắt", priceMin="9000000")]
            return self.ok(productOfferV2={"nodes": nodes, "pageInfo": {"hasNextPage": False}})
        if "generateShortLink" in q:
            if self.fail_links:
                return self.error(10035, "no access")
            return self.ok(generateShortLink={"shortLink": f"https://s.shopee.vn/{len(self.queries)}"})
        scroll = re.search(r'scrollId: "p(\d+)"', q)
        i = int(scroll.group(1)) if scroll else 0
        more = i + 1 < len(self.conversions)
        return self.ok(conversionReport={"nodes": self.conversions[i], "pageInfo": {"hasNextPage": more, "scrollId": f"p{i + 1}"}})

    @staticmethod
    def ok(**data):
        return httpx.Response(200, json={"data": data})

    @staticmethod
    def error(code, msg):
        return httpx.Response(200, json={"errors": [{"message": msg, "extensions": {"code": code, "message": msg}}]})

    @staticmethod
    def product(i, name, **kw):
        return {"itemId": i, "shopId": 9, "productName": f"{name} {i}", "productLink": f"https://shopee.vn/product/9/{i}", "imageUrl": f"https://cf.shopee.vn/{i}.jpg",
                "priceMin": "150000", "priceMax": "160000", "commissionRate": "0.12", "sales": 5000, "ratingStar": "4.9", **kw}


@pytest.fixture
def api():
    return FakeShopee()


def _client(api, waits=None) -> ShopeeClient:
    return ShopeeClient("app", "bimat", "https://shopee.test/graphql", httpx.MockTransport(api), sleep=(waits if waits is not None else []).append)


def test_sign_matches_documented_formula():
    import hashlib

    assert sign("1", "s", 2, "{}") == hashlib.sha256(b"12{}s").hexdigest()


def test_rate_limit_retries_then_other_errors_raise(api):
    api.limited, waits = 2, []
    assert _client(api, waits).product_offers("dao")[0]
    assert waits == [5, 10]
    api.fail_links = True
    with pytest.raises(ShopeeError, match="10035"):
        _client(api).short_link("https://shopee.vn/product/1/1", ["a"])
    with pytest.raises(ValueError):
        _client(api).short_link("https://shopee.vn/product/1/1", ["bep01_20261208"])  # ô Sub_id không nhận dấu _


def test_hunt_by_channel_keywords(ses, settings, api):
    ses.add_all([Channel(code="bep01", platform="tiktok", niche="Bếp", keywords='dao "nhật", chảo'), Channel(code="off01", platform="tiktok", niche="Áo", enabled=False)])
    ses.add(Product(url="https://shopee.vn/product/9/1", name="cũ", category="Nhà cửa", image_urls="https://a/1.jpg\nhttps://a/2.jpg"))
    ses.commit()
    added, _ = hunt_products(ses, _client(api), settings, lambda m: None)
    ps = {p.item_id: p for p in ses.exec(select(Product))}
    assert added == 1 and set(ps) == {"1", "2"}  # hàng ế và ngoài khoảng giá bị bỏ
    assert ps["2"].category == "Bếp" and ps["2"].score > 0 and ps["2"].source == "openapi" and ps["2"].commission_rate == 0.12
    assert ps["1"].category == "Nhà cửa" and ps["1"].image_urls.count("\n") == 1  # không ghi đè dữ liệu nhập tay
    assert channel_searches([Channel(code="x1", platform="tiktok")]) == [("", "")]


def test_short_links_use_three_sub_ids(ses, settings, api):
    ses.add(Channel(code="bep01", platform="tiktok", daily_quota=2, started_on=date(2026, 1, 1)))
    ses.add_all([Product(url=f"https://shopee.vn/product/9/{i}", name=f"M{i}", score=9 - i, price_vnd=100000, category="Bếp") for i in range(4)])
    ses.commit()
    plan_day(ses, D, settings.model_copy(update={"multi_every": 2, "multi_count": 2}))
    api.fail_links = True
    assert create_short_links(ses, D, _client(api), lambda m: None) == (0, 3)
    api.fail_links = False
    assert create_short_links(ses, D, _client(api), lambda m: None) == (3, 0)
    assert '["bep01", "20261208", "v1"]' in api.queries[-3]
    assert all(l.short_link for l in ses.exec(select(AffiliateLink))) and ses.exec(select(VideoItem)).one().short_link
    assert {v.status for v in ses.exec(select(Video))} == {VideoStatus.LINK_READY}
    n = len(api.queries)
    assert create_short_links(ses, D, _client(api), lambda m: None) == (0, 0) and len(api.queries) == n  # chạy lại không tạo trùng


def _order(oid, utm, status="COMPLETED", commission="12000.4", **item):
    return {"conversionId": 1, "purchaseTime": 1796700000, "utmContent": utm, "orders": [{"orderId": oid, "orderStatus": status, "items": [
        {"itemId": 11, "modelId": 2, "itemName": "Dao", "itemPrice": "100000", "qty": 2, "actualAmount": "190000", "itemTotalCommission": commission, "fraudStatus": "VERIFIED", **item}]}]}


def test_sync_commissions_pages_and_matches_csv(ses, api):
    ses.add_all([Channel(code="bep01", platform="tiktok"), Product(url="u", name="Dao")])
    ses.commit()
    ses.add(Video(product_id=1, channel_id=1, run_date=D))
    ses.commit()
    ses.add(AffiliateLink(video_id=1, product_id=1, subid="bep01_20261208_v1"))
    ses.commit()
    api.conversions = [[_order("A", "bep01-20261208-v1--"), _order("B", "----", "PENDING")], [_order("C", "bep01-20261208-v1--", fraudStatus="FRAUD")]]
    res = sync_commissions(ses, _client(api))
    assert (res.rows, res.added, res.matched) == (3, 3, 2)
    rows = {c.order_id: c for c in ses.exec(select(Commission))}
    assert rows["A"].commission_vnd == 12000 and rows["A"].order_value_vnd == 190000 and rows["A"].video_id == 1 and rows["A"].channel_code == "bep01"
    assert rows["A"].status == CommissionStatus.COMPLETED and rows["B"].status == CommissionStatus.PENDING and rows["C"].status == CommissionStatus.CANCELLED
    # cùng đơn nhập lại từ CSV (sub id tách cột) thì cập nhật, không tính trùng
    csv = "ID đơn hàng,Trạng thái,Item id,ID Model,Hoa hồng,Sub_id1,Sub_id2,Sub_id3\nA,Hoàn thành,11,2,13000,bep01,20261208,v1\n"
    res = import_commissions(ses, csv)
    assert (res.added, res.updated, res.matched) == (0, 1, 1)


def test_subid_forms_and_split_columns(ses, settings, tmp_path):
    assert normalize_subid("BEP01-20261208-v1--") == normalize_subid("bep01_20261208_v1") == "bep01_20261208_v1"
    assert normalize_subid("bep01-2026-v1") == "" and normalize_subid("bep01_20261208_v12x") == ""
    ses.add_all([Channel(code="bep01", platform="tiktok", daily_quota=1), Product(url="https://shopee.vn/product/9/1", name="M", score=1)])
    ses.commit()
    plan_day(ses, D, settings)
    text = export_to_convert(ses, D, tmp_path).read_text(encoding="utf-8-sig")
    assert "bep01,20261208,v1," in text
    n, missing = import_short_links(ses, "Liên kết gốc,Sub_id1,Sub_id2,Sub_id3,Liên kết chuyển đổi\nhttps://shopee.vn/product/9/1,bep01,20261208,v1,https://s.shopee.vn/k\n")
    assert (n, missing) == (1, []) and ses.exec(select(AffiliateLink)).one().short_link == "https://s.shopee.vn/k"


def test_night_runs_whole_loop_and_survives_api_errors(settings, api):
    class Down:
        def complete(self, messages, json_mode=False):
            raise RuntimeError("muse tắt")

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(Channel(code="bep01", platform="tiktok", niche="Bếp", daily_quota=1))
        s.commit()
    settings = settings.model_copy(update={"max_attempts": 1})
    log: list[str] = []
    mk = lambda: Providers(Down(), None, None, None)  # noqa: E731
    counts = run_night(engine, settings, D, make_providers=mk, check=False, say=log.append, client=_client(api))
    text = "\n".join(log)
    assert counts == {"failed": 1} and "thêm 2" in text and "tạo 1" in text  # săn → kế hoạch → link → làm video
    with Session(engine) as s:
        assert s.exec(select(AffiliateLink)).one().short_link

    def broken(req):
        return httpx.Response(500, text="lỗi máy chủ")

    log.clear()
    run_night(engine, settings, date(2026, 12, 9), make_providers=mk, check=False, say=log.append, client=_client(broken))
    assert any("săn sản phẩm lỗi" in m for m in log) and any("1 video mới" in m for m in log)
