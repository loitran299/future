"""Chấm điểm sản phẩm và lưu vào DB.

Điểm = hoa hồng ước tính mỗi đơn (nghìn đồng) × độ bán chạy × hệ số rating.
Đây là công thức khởi đầu; tuần 4 sẽ cộng thêm điểm từ đối soát hoa hồng thật.
"""

import math
from datetime import datetime, timezone

from sqlmodel import Session, select

from backend.core.config import Settings
from backend.core.models import Product
from backend.sourcing.csv_source import ProductRow


def score_product(price_vnd: int, commission_rate: float, sold: int, rating: float, settings: Settings) -> float:
    if not (settings.min_price_vnd <= price_vnd <= settings.max_price_vnd):
        return 0.0
    commission_k = price_vnd * commission_rate / 1000
    demand = 1 + math.log10(sold + 1)
    rating_factor = rating / 5 if rating > 0 else 0.8  # chưa có rating: phạt nhẹ
    return round(commission_k * demand * rating_factor, 3)


def upsert_products(session: Session, rows: list[ProductRow], settings: Settings, source: str = "csv") -> tuple[int, int]:
    """Thêm mới hoặc cập nhật theo URL chuẩn. Trả (số mới, số cập nhật)."""
    added = updated = 0
    now = datetime.now(timezone.utc)
    for r in rows:
        p = session.exec(select(Product).where(Product.url == r.url)).first()
        if p is None:
            p = Product(url=r.url, name=r.name, source=source)
            added += 1
        else:
            updated += 1
        p.name = r.name
        p.shop_id, p.item_id = r.shop_id or p.shop_id, r.item_id or p.item_id
        p.price_vnd = r.price_vnd or p.price_vnd
        p.commission_rate = r.commission_rate or p.commission_rate
        p.sold = r.sold or p.sold
        p.rating = r.rating or p.rating
        p.category = r.category or p.category
        if r.image_urls:
            p.image_urls = "\n".join(r.image_urls)
        p.score = score_product(p.price_vnd, p.commission_rate, p.sold, p.rating, settings)
        p.updated_at = now
        session.add(p)
    session.commit()
    return added, updated
