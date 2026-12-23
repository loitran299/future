"""Tạo short link có sub id cho mọi video của ngày qua Shopee Affiliate Open API."""

from collections.abc import Callable
from datetime import date

from sqlmodel import Session, select

from backend.core.models import AffiliateLink, Product, Video, VideoItem, VideoStatus
from backend.links.subid import sub_ids
from backend.shopee.client import ShopeeClient, ShopeeError


def create_short_links(session: Session, run_date: date, client: ShopeeClient, log_fn: Callable[[str], None] = print) -> tuple[int, int]:
    """Trả (số link tạo được, số link lỗi). Lưu từng link ngay để chạy lại không tạo trùng.

    Lỗi 3 link liên tiếp thì dừng (sai khoá, bị chặn...), không gọi tiếp vô ích.
    """
    todo: list[tuple[AffiliateLink | VideoItem, AffiliateLink, Product]] = []
    for link, product in session.exec(
        select(AffiliateLink, Product).join(Video, Video.id == AffiliateLink.video_id).join(Product, Product.id == AffiliateLink.product_id)
        .where(Video.run_date == run_date, AffiliateLink.short_link == "").order_by(AffiliateLink.id)
    ):
        todo.append((link, link, product))
    for item, link, product in session.exec(
        select(VideoItem, AffiliateLink, Product).join(Video, Video.id == VideoItem.video_id)
        .join(AffiliateLink, AffiliateLink.video_id == VideoItem.video_id).join(Product, Product.id == VideoItem.product_id)
        .where(Video.run_date == run_date, VideoItem.short_link == "").order_by(VideoItem.id)
    ):
        todo.append((item, link, product))

    made = failed = streak = 0
    for row, link, product in todo:
        subid, url = link.subid, product.url
        try:
            short = client.short_link(url, sub_ids(subid))
        except ShopeeError as e:
            failed, streak = failed + 1, streak + 1
            log_fn(f"Không tạo được link {subid}: {e}")
            if streak >= 3:
                log_fn("Dừng tạo link vì lỗi liên tiếp; các link còn lại để lần chạy sau.")
                failed += len(todo) - made - failed
                break
            continue
        streak = 0
        row.short_link = short
        session.add(row)
        if row is link:
            video = session.get(Video, link.video_id)
            if video.status == VideoStatus.PLANNED:
                video.status = VideoStatus.LINK_READY
                session.add(video)
        session.commit()
        made += 1
    return made, failed
