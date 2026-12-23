"""Săn sản phẩm hot qua Shopee Affiliate Open API, theo từ khoá của từng kênh đang bật.

Từ khoá lấy ở `channels.keywords` (nhiều từ cách nhau dấu phẩy), trống thì dùng `niche`; kênh không
có cả hai thì lấy sản phẩm bán chạy nói chung. API không trả tên ngành, nên `category` được gán
bằng ngách của kênh để planner ghép đúng kênh.
"""

from collections.abc import Callable

from sqlmodel import Session, select

from backend.core.config import Settings
from backend.core.models import Channel, Product
from backend.shopee.client import ShopeeClient, ShopeeError
from backend.sourcing.csv_source import ProductRow, canonical_url, parse_float
from backend.sourcing.scoring import upsert_products


def _row(node: dict, category: str) -> ProductRow | None:
    shop, item, name = str(node.get("shopId") or ""), str(node.get("itemId") or ""), (node.get("productName") or "").strip()
    link = node.get("productLink") or ""
    if not name or not ((shop and item) or link):
        return None
    image = node.get("imageUrl") or ""
    return ProductRow(
        url=f"https://shopee.vn/product/{shop}/{item}" if shop and item else canonical_url(link),
        name=name, shop_id=shop, item_id=item,
        price_vnd=round(parse_float(str(node.get("priceMin") or ""))),
        commission_rate=parse_float(str(node.get("commissionRate") or "")),
        sold=int(node.get("sales") or 0),
        rating=parse_float(str(node.get("ratingStar") or "")),
        category=category,
        image_urls=[image] if image.startswith("http") else [],
    )


class ShopeeApiSource:
    """ProductSource cho một từ khoá: sản phẩm bán chạy và hoa hồng cao, `pages` trang mỗi kiểu xếp."""

    def __init__(self, client: ShopeeClient, keyword: str, category: str, pages: int = 1):
        self.client, self.keyword, self.category, self.pages = client, keyword, category, pages

    def fetch(self) -> list[ProductRow]:
        rows: dict[str, ProductRow] = {}
        for sort_type in (2, 5):
            for page in range(1, self.pages + 1):
                nodes, more = self.client.product_offers(self.keyword, sort_type, page)
                for r in (_row(n, self.category) for n in nodes):
                    if r:
                        rows.setdefault(r.url, r)
                if not more:
                    break
        return list(rows.values())


def channel_searches(channels: list[Channel]) -> list[tuple[str, str]]:
    """[(từ khoá, ngành gán)] không trùng, theo thứ tự kênh."""
    out: dict[tuple[str, str], None] = {}
    for ch in channels:
        words = [w.strip() for w in (ch.keywords or ch.niche).split(",") if w.strip()] or [""]
        for w in words:
            out[(w, ch.niche or w)] = None
    return list(out)


def hunt_products(session: Session, client: ShopeeClient, settings: Settings, log_fn: Callable[[str], None] = print) -> tuple[int, int]:
    """Tìm sản phẩm cho mọi kênh đang bật, lọc và lưu. Trả (thêm mới, cập nhật).

    Một từ khoá lỗi thì ghi lại và làm tiếp; mọi từ khoá đều lỗi thì báo lỗi.
    """
    channels = list(session.exec(select(Channel).where(Channel.enabled == True).order_by(Channel.id)))  # noqa: E712
    searches = channel_searches(channels)
    added = updated = failed = 0
    last: ShopeeError | None = None
    for word, category in searches:
        try:
            rows = ShopeeApiSource(client, word, category, settings.hunt_pages).fetch()
        except ShopeeError as e:
            failed, last = failed + 1, e
            log_fn(f"Tìm '{word or 'bán chạy'}' lỗi: {e}")
            continue
        good = [
            r for r in rows
            if settings.min_price_vnd <= r.price_vnd <= settings.max_price_vnd and r.sold >= settings.hunt_min_sold
            and r.rating >= settings.hunt_min_rating and r.image_urls
        ]
        for r in good:  # giữ ngành và bộ ảnh đã có (CSV thường nhiều ảnh hơn API)
            old = session.exec(select(Product).where(Product.url == r.url)).first()
            if old and old.category:
                r.category = ""
            if old and old.image_urls:
                r.image_urls = []
        a, u = upsert_products(session, good, settings, source="openapi")
        added, updated = added + a, updated + u
        log_fn(f"Tìm '{word or 'bán chạy'}': {len(rows)} sản phẩm, {len(good)} đạt điều kiện, {a} mới.")
    if last and failed == len(searches):
        raise last
    return added, updated
