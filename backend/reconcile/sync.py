"""Kéo báo cáo đơn hàng từ Shopee Affiliate Open API vào bảng `commission` (thay cho nhập CSV)."""

import time
from datetime import datetime

from sqlmodel import Session

from backend.links.subid import normalize_subid
from backend.reconcile.importer import VN_TZ, ImportResult, OrderRow, save_orders
from backend.shopee.client import REPORT_MAX_DAYS, ShopeeClient
from backend.sourcing.csv_source import parse_float


def _vnd(text) -> int:
    return round(parse_float(str(text or "")))


def to_rows(nodes: list[dict]) -> list[OrderRow]:
    rows = []
    for n in nodes:
        when = datetime.fromtimestamp(n["purchaseTime"], VN_TZ) if n.get("purchaseTime") else None
        subid = normalize_subid(n.get("utmContent") or "")
        for o in n.get("orders") or []:
            for it in o.get("items") or []:
                status = str(o.get("orderStatus") or "")
                if it.get("fraudStatus") == "FRAUD":
                    status += " FRAUD"
                # khoá giống báo cáo CSV để nhập cả hai nguồn không bị tính trùng
                key = "-".join(str(x) for x in (it.get("itemId"), it.get("modelId")) if x)
                value = _vnd(it.get("actualAmount")) or _vnd(it.get("itemPrice")) * max(int(it.get("qty") or 1), 1)
                rows.append(OrderRow(order_id=str(o.get("orderId") or ""), item_key=key, item_name=it.get("itemName") or "",
                                     status_raw=status, commission_vnd=_vnd(it.get("itemTotalCommission")),
                                     order_value_vnd=value, ordered_at=when, subid=subid))
    return [r for r in rows if r.order_id]


def sync_commissions(session: Session, client: ShopeeClient, days: int = 60) -> ImportResult:
    """Lấy đơn của `days` ngày gần nhất (đơn cũ được cập nhật trạng thái)."""
    end = int(time.time())
    return save_orders(session, to_rows(client.conversions(end - min(max(days, 1), REPORT_MAX_DAYS) * 86400, end)))
