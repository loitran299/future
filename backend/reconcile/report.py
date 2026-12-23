"""Báo cáo hoa hồng theo kênh / mẫu kịch bản / ngành / sản phẩm / video, và đưa điểm về bước chọn sản phẩm."""

from collections import defaultdict
from datetime import date, datetime, time

from sqlmodel import Session, select

from backend.core.config import Settings
from backend.core.models import Channel, Commission, CommissionStatus, Product, Video, VideoStatus
from backend.reconcile.importer import VN_TZ
from backend.sourcing.scoring import product_score

GROUPS = ("channel", "template", "hook", "category", "product", "video")


def _since_dt(since: date | None) -> datetime | None:
    return datetime.combine(since, time.min, tzinfo=VN_TZ) if since else None


def _commissions(session: Session, since: date | None) -> list[Commission]:
    q = select(Commission)
    if since:
        q = q.where((Commission.ordered_at == None) | (Commission.ordered_at >= _since_dt(since)))  # noqa: E711
    return list(session.exec(q))


def totals(session: Session, since: date | None = None, tax_rate: float = 0.0) -> dict:
    """Tổng quan: số đơn, hoa hồng (không tính đơn huỷ), đã xác nhận, ước tính sau thuế, phần không khớp subid."""
    t = {"orders": 0, "cancelled": 0, "commission_vnd": 0, "confirmed_vnd": 0, "pending_vnd": 0, "unmatched_vnd": 0, "order_value_vnd": 0}
    orders, cancelled = set(), set()
    for c in _commissions(session, since):
        if c.status == CommissionStatus.CANCELLED:
            cancelled.add(c.order_id)
            continue
        orders.add(c.order_id)
        t["commission_vnd"] += c.commission_vnd
        t["order_value_vnd"] += c.order_value_vnd
        t["confirmed_vnd" if c.status == CommissionStatus.COMPLETED else "pending_vnd"] += c.commission_vnd
        if c.video_id is None:
            t["unmatched_vnd"] += c.commission_vnd
    t["net_vnd"] = round(t["commission_vnd"] * (1 - tax_rate))
    t["orders"], t["cancelled"] = len(orders), len(cancelled - orders)
    return t


def _key(by: str, v: Video, p: Product, ch: Channel) -> str:
    return {
        "channel": ch.code,
        "template": v.template or "(chưa có)",
        "hook": v.hook_pattern or "(không rõ)",
        "category": p.category or "(không rõ)",
        "product": p.name,
        "video": f"v{v.id} {ch.code} {v.run_date:%d/%m} {p.name[:40]}",
    }[by]


def breakdown(session: Session, by: str = "channel", since: date | None = None) -> list[dict]:
    """Mỗi nhóm: số video đã đăng, số đơn, hoa hồng, hoa hồng trung bình mỗi video đăng. Xếp theo hoa hồng."""
    if by not in GROUPS:
        raise ValueError(f"Nhóm theo một trong: {', '.join(GROUPS)}")
    rows: dict[str, dict] = defaultdict(lambda: {"posted": 0, "orders": 0, "commission_vnd": 0, "confirmed_vnd": 0})
    q = (select(Video, Product, Channel).join(Product, Product.id == Video.product_id).join(Channel, Channel.id == Video.channel_id))
    videos = {v.id: (v, p, ch) for v, p, ch in session.exec(q)}
    for v, p, ch in videos.values():
        if v.status == VideoStatus.POSTED and (since is None or v.run_date >= since):
            rows[_key(by, v, p, ch)]["posted"] += 1
    orders: dict[str, set] = defaultdict(set)
    for c in _commissions(session, since):
        if c.status == CommissionStatus.CANCELLED or c.video_id not in videos:
            continue
        k = _key(by, *videos[c.video_id])
        r = rows[k]
        orders[k].add(c.order_id)
        r["commission_vnd"] += c.commission_vnd
        if c.status == CommissionStatus.COMPLETED:
            r["confirmed_vnd"] += c.commission_vnd
    out = []
    for k, r in rows.items():
        r["orders"] = len(orders[k])
        r["per_posted_vnd"] = round(r["commission_vnd"] / r["posted"]) if r["posted"] else 0
        if by != "video" or r["orders"]:  # theo video thì chỉ liệt kê video có đơn
            out.append({"key": k, **r})
    return sorted(out, key=lambda r: (-r["commission_vnd"], -r["orders"], -r["posted"], r["key"]))


def apply_feedback(session: Session, settings: Settings) -> int:
    """Cập nhật số đơn và hoa hồng của từng sản phẩm từ đối soát, rồi tính lại điểm. Trả số sản phẩm có đơn."""
    earned: dict[int, int] = defaultdict(int)
    orders: dict[int, set] = defaultdict(set)
    rows = session.exec(
        select(Commission, Video.product_id).join(Video, Video.id == Commission.video_id)
        .where(Commission.status != CommissionStatus.CANCELLED)
    ).all()
    for c, pid in rows:
        earned[pid] += c.commission_vnd
        orders[pid].add(c.order_id)
    for p in session.exec(select(Product)):
        p.orders, p.commission_earned_vnd = len(orders.get(p.id, ())), earned.get(p.id, 0)
        p.score = product_score(p, settings)
        session.add(p)
    session.commit()
    return len(orders)


def vnd(n: int) -> str:
    return f"{n:,}đ".replace(",", ".")


def text_report(session: Session, since: date | None, by: str = "channel", top: int = 10, tax_rate: float = 0.0) -> str:
    """Tóm tắt dạng chữ (in ra CLI hoặc gửi Telegram)."""
    t = totals(session, since, tax_rate)
    head = f"Hoa hồng từ {since:%d/%m/%Y}" if since else "Hoa hồng từ trước tới nay"
    lines = [
        f"{head}: {vnd(t['commission_vnd'])} từ {t['orders']} đơn (đã xác nhận {vnd(t['confirmed_vnd'])}, chờ {vnd(t['pending_vnd'])}).",
        *([f"Ước tính thực nhận sau thuế {tax_rate:.0%}: {vnd(t['net_vnd'])}."] if tax_rate else []),
        f"Đơn huỷ: {t['cancelled']}. Không khớp subid: {vnd(t['unmatched_vnd'])}.",
        f"Theo {by}:",
    ]
    for r in breakdown(session, by, since)[:top]:
        lines.append(f"  {r['key'][:50]}: {vnd(r['commission_vnd'])}, {r['orders']} đơn, {r['posted']} video đăng"
                     + (f", {vnd(r['per_posted_vnd'])}/video" if r["posted"] else ""))
    return "\n".join(lines)
