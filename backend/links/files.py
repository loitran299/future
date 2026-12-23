"""Xuất/nhập file link.

Khi chưa có Open API: xuất `links_to_convert_<ngày>.csv` (link sản phẩm + subid) để tạo
link rút gọn trên trang Shopee Affiliate, rồi nhập lại file có cột subid + short link.

Video nhiều sản phẩm có nhiều dòng cùng subid (mỗi sản phẩm một dòng); khi nhập, cột
`product_url` cho biết link thuộc sản phẩm nào.
"""

import csv
import io
from datetime import date
from pathlib import Path

from sqlmodel import Session, select

from backend.core.models import AffiliateLink, Channel, Product, Video, VideoItem, VideoStatus
from backend.links.subid import normalize_subid, sub_ids
from backend.sourcing.csv_source import _key, canonical_url

_SUBID_COLS = {"subid", "subids"}
_SUBID_PARTS = [f"subid{i}" for i in range(1, 6)]  # file Shopee: mỗi phần một cột
_LINK_COLS = {"shortlink", "link", "affiliatelink", "linkrutgon", "customlink", "linkaffiliate", "lienketchuyendoi", "lienketrutgon"}
_URL_COLS = {"producturl", "linksanpham", "productlink", "originallink", "linkgoc", "lienketgoc"}


def _items(session: Session, run_date: date) -> list[tuple[VideoItem, Product, AffiliateLink, Channel]]:
    """Sản phẩm thêm của các video nhiều sản phẩm trong ngày."""
    return session.exec(
        select(VideoItem, Product, AffiliateLink, Channel)
        .join(Video, Video.id == VideoItem.video_id)
        .join(Product, Product.id == VideoItem.product_id)
        .join(AffiliateLink, AffiliateLink.video_id == VideoItem.video_id)
        .join(Channel, Channel.id == Video.channel_id)
        .where(Video.run_date == run_date)
        .order_by(Channel.code, VideoItem.video_id, VideoItem.position)
    ).all()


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
    extra = [r for r in _items(session, run_date) if not r[0].short_link]
    if not rows and not extra:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"links_to_convert_{run_date:%Y-%m-%d}.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["subid", "product_url", "product_name", "channel", "sub_id1", "sub_id2", "sub_id3", "short_link"])
        for video, link, product, channel in rows:
            w.writerow([link.subid, product.url, product.name, channel.code, *sub_ids(link.subid), ""])
        for item, product, link, channel in extra:
            w.writerow([link.subid, product.url, product.name, channel.code, *sub_ids(link.subid), ""])
    return path


def import_short_links(session: Session, text: str) -> tuple[int, list[str]]:
    """Nhập CSV có cột subid và short link. Trả (số link cập nhật, danh sách subid không tìm thấy)."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = reader.fieldnames or []
    sub_col = next((c for c in cols if _key(c) in _SUBID_COLS), None)
    part_cols = [c for k in _SUBID_PARTS for c in cols if _key(c) == k]
    link_col = next((c for c in cols if _key(c) in {_key(x) for x in _LINK_COLS}), None)
    url_col = next((c for c in cols if _key(c) in _URL_COLS), None)
    if not (sub_col or part_cols) or not link_col:
        raise ValueError(f"Cần cột subid và cột short link. Các cột đang có: {cols}")
    updated, missing = 0, []
    for rec in reader:
        raw = "-".join((rec.get(c) or "").strip() for c in ([sub_col] if sub_col else part_cols)).strip("-")
        subid, url = normalize_subid(raw) or raw, (rec.get(link_col) or "").strip()
        if not subid or not url.startswith("http"):
            continue
        link = session.exec(select(AffiliateLink).where(AffiliateLink.subid == subid)).first()
        if link is None:
            missing.append(subid)
            continue
        product_url = canonical_url((rec.get(url_col) or "").strip()) if url_col else ""
        if product_url:
            product = session.exec(select(Product).where(Product.url == product_url)).first()
            if product and product.id != link.product_id:
                item = session.exec(select(VideoItem).where(VideoItem.video_id == link.video_id, VideoItem.product_id == product.id)).first()
                if item is None:
                    missing.append(f"{subid} ({product_url})")
                    continue
                item.short_link = url
                session.add(item)
                updated += 1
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
        for item, product, link, channel in _items(session, run_date):
            w.writerow([channel.code, channel.platform, item.video_id, link.subid, product.name, product.price_vnd, product.url, item.short_link])
    return path
