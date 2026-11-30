"""Xuất/nhập file link.

Khi chưa có Open API: xuất `links_to_convert_<ngày>.csv` (link sản phẩm + subid) để tạo
link rút gọn trên trang Shopee Affiliate, rồi nhập lại file có cột subid + short link.
"""

import csv
import io
from datetime import date
from pathlib import Path

from sqlmodel import Session, select

from backend.core.models import AffiliateLink, Channel, Product, Video, VideoStatus
from backend.sourcing.csv_source import _key

_SUBID_COLS = {"subid", "subid1", "sub_id", "subids"}
_LINK_COLS = {"shortlink", "link", "affiliatelink", "linkrutgon", "customlink", "linkaffiliate"}


def _day_rows(session: Session, run_date: date):
    return session.exec(
        select(Video, AffiliateLink, Product, Channel)
        .join(AffiliateLink, AffiliateLink.video_id == Video.id)
        .join(Product, Product.id == Video.product_id)
        .join(Channel, Channel.id == Video.channel_id)
        .where(Video.run_date == run_date)
        .order_by(Channel.code, Video.id)
    ).all()


def export_to_convert(session: Session, run_date: date, out_dir: Path) -> Path | None:
    """File link cần tạo short link (chỉ những link còn trống). None nếu không còn link nào."""
    rows = [r for r in _day_rows(session, run_date) if not r[1].short_link]
    if not rows:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"links_to_convert_{run_date:%Y-%m-%d}.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["subid", "product_url", "product_name", "channel", "short_link"])
        for video, link, product, channel in rows:
            w.writerow([link.subid, product.url, product.name, channel.code, ""])
    return path


def import_short_links(session: Session, text: str) -> tuple[int, list[str]]:
    """Nhập CSV có cột subid và short link. Trả (số link cập nhật, danh sách subid không tìm thấy)."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = reader.fieldnames or []
    sub_col = next((c for c in cols if _key(c) in {_key(x) for x in _SUBID_COLS}), None)
    link_col = next((c for c in cols if _key(c) in {_key(x) for x in _LINK_COLS}), None)
    if not sub_col or not link_col:
        raise ValueError(f"Cần cột subid và cột short link. Các cột đang có: {cols}")
    updated, missing = 0, []
    for rec in reader:
        subid, url = (rec.get(sub_col) or "").strip(), (rec.get(link_col) or "").strip()
        if not subid or not url.startswith("http"):
            continue
        link = session.exec(select(AffiliateLink).where(AffiliateLink.subid == subid)).first()
        if link is None:
            missing.append(subid)
            continue
        link.short_link = url
        video = session.get(Video, link.video_id)
        if video and video.status == VideoStatus.PLANNED:
            video.status = VideoStatus.LINK_READY
            session.add(video)
        session.add(link)
        updated += 1
    session.commit()
    return updated, missing


def export_daily_links(session: Session, run_date: date, out_dir: Path) -> Path:
    """`links_<ngày>.csv`: mọi link của ngày (đúng yêu cầu 'lưu file')."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"links_{run_date:%Y-%m-%d}.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["channel", "platform", "video_id", "subid", "product_name", "price_vnd", "product_url", "short_link"])
        for video, link, product, channel in _day_rows(session, run_date):
            w.writerow([channel.code, channel.platform, video.id, link.subid, product.name, product.price_vnd, product.url, link.short_link])
    return path
