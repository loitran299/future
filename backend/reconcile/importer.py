"""Nhập báo cáo đơn hàng/hoa hồng (CSV tải từ trang Shopee Affiliate) vào bảng `commissions`.

Tên cột linh hoạt (tiếng Việt/Anh, có dấu hay không). Mỗi dòng là một sản phẩm trong đơn;
khoá là (mã đơn, item id + model id), nên nhập lại báo cáo mới hơn chỉ cập nhật trạng thái
và tiền. Subid của mình (`kenh_ngay_vID`) được tìm trong mọi cột Sub_id, kể cả khi Shopee
gộp các sub id bằng dấu "-" hay tách mỗi phần một cột.

Tên cột thật cần đối chiếu với file xuất thật khi có tài khoản; thêm bí danh vào `ALIASES`.
"""

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select

from backend.links.subid import normalize_subid
from backend.core.models import AffiliateLink, Channel, Commission, CommissionStatus, Video
from backend.sourcing.csv_source import _key, parse_int

ALIASES: dict[str, list[str]] = {
    "order_id": ["ID đơn hàng", "Mã đơn hàng", "order id", "orderid", "order_sn", "Checkout id"],
    "status": ["Trạng thái đặt hàng", "Trạng thái đơn hàng", "Trạng thái", "order status", "status", "conversion status"],
    "item_id": ["Item id", "ID sản phẩm", "item id", "itemid"],
    "model_id": ["ID Model", "model id", "modelid"],
    "item_name": ["Tên Item", "Tên sản phẩm", "item name", "product name"],
    "price": ["Giá(₫)", "Giá", "price", "item price"],
    "qty": ["Số lượng", "quantity", "qty"],
    "order_value": ["Giá trị đơn hàng(₫)", "Giá trị mua(₫)", "purchase value", "order value", "Giá trị đơn hàng"],
    # ưu tiên hoa hồng ròng của mình, rồi hoa hồng của dòng sản phẩm, cuối cùng mới tới cả đơn
    "commission": ["Hoa hồng ròng tiếp thị liên kết(₫)", "net commission", "affiliate net commission",
                   "Tổng hoa hồng sản phẩm(₫)", "item total commission", "item commission",
                   "Hoa hồng", "commission", "Tổng hoa hồng đơn hàng(₫)", "order total commission"],
    "ordered_at": ["Thời Gian Đặt Hàng", "Thời gian đặt hàng", "purchase time", "order time", "order date", "Ngày đặt hàng"],
}
VN_TZ = timezone(timedelta(hours=7))  # giờ trong báo cáo Shopee Việt Nam
_CANCELLED = ("huy", "cancel", "chuathanhtoan", "unpaid", "hoantien", "trahang", "refund", "invalid", "khonghople", "fraud")
_COMPLETED = ("hoanthanh", "completed", "dahoanthanh", "daxacnhan", "confirmed", "paid", "dathanhtoan")


@dataclass
class ImportResult:
    rows: int = 0
    added: int = 0
    updated: int = 0
    matched: int = 0  # dòng có subid của mình
    unmatched_subids: list[str] = field(default_factory=list)  # subid đúng dạng nhưng không có trong DB


@dataclass
class OrderRow:
    """Một dòng sản phẩm trong đơn, từ CSV hoặc Open API."""

    order_id: str
    item_key: str
    item_name: str = ""
    status_raw: str = ""
    commission_vnd: int = 0
    order_value_vnd: int = 0
    ordered_at: datetime | None = None
    subid: str = ""


def parse_money(text: str) -> int:
    """'12.345₫' -> 12345, '1,234.56' -> 1235, '1234.5' -> 1235, '' -> 0."""
    t = re.sub(r"[^0-9.,]", "", text or "")
    m = re.fullmatch(r"([0-9.,]*?[0-9])[.,](\d{1,2})", t)
    if m:  # có phần thập phân 1–2 chữ số: làm tròn về đồng
        whole = re.sub(r"[.,]", "", m.group(1))
        return int(float(f"{whole}.{m.group(2)}") + 0.5)
    return parse_int(t)


def map_status(raw: str) -> CommissionStatus:
    k = _key(raw)
    if any(w in k for w in _CANCELLED):
        return CommissionStatus.CANCELLED
    if any(w in k for w in _COMPLETED):
        return CommissionStatus.COMPLETED
    return CommissionStatus.PENDING


def _parse_time(text: str) -> datetime | None:
    t = (text or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(t, fmt).replace(tzinfo=VN_TZ)
        except ValueError:
            continue
    return None


def find_subid(rec: dict[str, str], subid_cols: list[str]) -> str:
    for c in subid_cols:
        if found := normalize_subid(rec.get(c) or ""):
            return found
    return normalize_subid("-".join((rec.get(c) or "").strip() for c in subid_cols))


def import_commissions(session: Session, text: str) -> ImportResult:
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = reader.fieldnames or []
    keyed = {_key(c): c for c in cols}
    col: dict[str, str] = {}
    for fld, names in ALIASES.items():
        for n in names:
            if _key(n) in keyed:
                col[fld] = keyed[_key(n)]
                break
    subid_cols = [c for c in cols if _key(c).startswith("subid")]
    if "order_id" not in col or "commission" not in col or not subid_cols:
        raise ValueError(f"Cần cột mã đơn hàng, hoa hồng và ít nhất một cột Sub_id. Các cột đang có: {cols}")

    def get(rec, fld):
        return (rec.get(col[fld]) or "").strip() if fld in col else ""

    rows = []
    for rec in reader:
        order_id = get(rec, "order_id")
        if not order_id:
            continue
        value = parse_money(get(rec, "order_value"))
        if not value and get(rec, "price"):
            value = parse_money(get(rec, "price")) * max(parse_int(get(rec, "qty")), 1)
        rows.append(OrderRow(
            order_id=order_id,
            item_key="-".join(x for x in (get(rec, "item_id"), get(rec, "model_id")) if x),
            item_name=get(rec, "item_name"),
            status_raw=get(rec, "status"),
            commission_vnd=parse_money(get(rec, "commission")),
            order_value_vnd=value,
            ordered_at=_parse_time(get(rec, "ordered_at")),
            subid=find_subid(rec, subid_cols),
        ))
    return save_orders(session, rows)


def save_orders(session: Session, rows: list[OrderRow]) -> ImportResult:
    """Thêm hoặc cập nhật theo (mã đơn, item_key), khớp subid với video."""
    links = {l.subid: l for l in session.exec(select(AffiliateLink))}
    codes = {c.id: c.code for c in session.exec(select(Channel))}
    res = ImportResult()
    now = datetime.now(timezone.utc)
    for r in rows:
        res.rows += 1
        c = session.exec(select(Commission).where(Commission.order_id == r.order_id, Commission.item_key == r.item_key)).first()
        if c is None:
            c = Commission(order_id=r.order_id, item_key=r.item_key)
            res.added += 1
        else:
            res.updated += 1
        c.item_name = r.item_name[:300]
        c.status_raw = r.status_raw[:100]
        c.status = map_status(c.status_raw)
        c.commission_vnd, c.order_value_vnd = r.commission_vnd, r.order_value_vnd
        c.ordered_at = r.ordered_at or c.ordered_at
        c.subid = r.subid
        link = links.get(c.subid)
        if link:
            c.video_id = link.video_id
            v = session.get(Video, link.video_id)
            c.channel_code = codes.get(v.channel_id, "") if v else ""
            res.matched += 1
        else:
            c.video_id, c.channel_code = None, ""
            if c.subid and c.subid not in res.unmatched_subids:
                res.unmatched_subids.append(c.subid)
        c.updated_at = now
        session.add(c)
    session.commit()
    return res
