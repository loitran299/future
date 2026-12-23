"""Lên kế hoạch một ngày: chọn sản phẩm cho từng kênh, tạo video + subid.

Quy tắc (docs/wiki/workflows/daily-run.md bước 1–2):
- mỗi kênh đang bật nhận tối đa `daily_quota` video;
- kênh có `niche` chỉ nhận sản phẩm có `category` chứa niche (không phân biệt hoa thường);
- không lặp sản phẩm giữa các kênh trong cùng ngày, và bỏ sản phẩm đã dùng trong `reuse_after_days` ngày;
- sản phẩm điểm 0 (ngoài khoảng giá) bị bỏ;
- cứ video thứ `multi_every` của kênh (đếm mọi ngày, vì mỗi kênh chỉ 1–2 bài/ngày) là video nhiều sản phẩm: thêm `multi_count - 1` sản phẩm
  cùng ngành với sản phẩm chính (bảng `video_item`); không đủ sản phẩm thì làm video thường.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlmodel import Session, select

from backend.core.config import Settings
from backend.core.models import AffiliateLink, Channel, Product, Video, VideoItem
from backend.links.subid import make_subid


@dataclass
class DayPlan:
    run_date: date
    created: dict[str, int]  # mã kênh -> số video mới
    short: dict[str, int]  # mã kênh -> số video còn thiếu vì hết sản phẩm phù hợp

    @property
    def total(self) -> int:
        return sum(self.created.values())


def _matches(niche: str, category: str) -> bool:
    return not niche or niche.lower() in category.lower()


def effective_quota(channel: Channel, run_date: date, settings: Settings) -> int:
    """Số bài/ngày của kênh; kênh đang nuôi (warmup) hoặc vừa bị nhắc vi phạm thì bị giới hạn, tạm nghỉ thì 0."""
    if channel.paused_until and run_date <= channel.paused_until:
        return 0
    start = channel.started_on or channel.created_at.date()
    if (run_date - start).days < settings.warmup_days:
        return min(channel.daily_quota, settings.warmup_quota)
    if channel.slow_until and run_date <= channel.slow_until:
        return min(channel.daily_quota, 1)
    return channel.daily_quota


def plan_day(session: Session, run_date: date, settings: Settings) -> DayPlan:
    channels = session.exec(select(Channel).where(Channel.enabled == True).order_by(Channel.id)).all()  # noqa: E712
    cutoff = run_date - timedelta(days=settings.reuse_after_days)
    winner_cutoff = run_date - timedelta(days=min(settings.winner_reuse_days, settings.reuse_after_days))
    products = session.exec(select(Product).where(Product.score > 0).order_by(Product.score.desc(), Product.id)).all()

    used_today = set(session.exec(select(Video.product_id).where(Video.run_date == run_date)).all())
    used_today |= set(session.exec(
        select(VideoItem.product_id).join(Video, Video.id == VideoItem.video_id).where(Video.run_date == run_date)
    ).all())

    def usable(p: Product, ch: Channel) -> bool:
        if p.id in used_today or not _matches(ch.niche, p.category):
            return False
        if p.last_used_on and p.last_used_on != run_date:
            # sản phẩm đã ra đơn được làm lại sớm hơn (biến thể mới cho kênh khác/mẫu khác)
            if p.last_used_on > (winner_cutoff if p.orders > 0 else cutoff):
                return False
        return True
    created: dict[str, int] = {}
    short: dict[str, int] = {}

    for ch in channels:
        have = len(session.exec(select(Video.id).where(Video.run_date == run_date, Video.channel_id == ch.id)).all())
        need = max(effective_quota(ch, run_date, settings) - have, 0)
        made = 0
        total_before = len(session.exec(select(Video.id).where(Video.channel_id == ch.id)).all())
        for p in products:
            if made >= need:
                break
            if not usable(p, ch):
                continue
            extras: list[Product] = []
            nth = total_before + made + 1  # video thứ mấy của kênh từ trước tới nay
            if settings.multi_every > 0 and settings.multi_count > 1 and nth % settings.multi_every == 0:
                cat = p.category.strip().lower()
                for q in products:
                    if len(extras) >= settings.multi_count - 1:
                        break
                    if q.id != p.id and cat and q.category.strip().lower() == cat and usable(q, ch):
                        extras.append(q)
                if len(extras) < settings.multi_count - 1:
                    extras = []
            video = Video(product_id=p.id, channel_id=ch.id, run_date=run_date, kind="multi" if extras else "single")
            session.add(video)
            session.flush()
            session.add(AffiliateLink(video_id=video.id, product_id=p.id, subid=make_subid(ch.code, run_date, video.id)))
            for pos, q in enumerate([p, *extras]):
                if pos:
                    session.add(VideoItem(video_id=video.id, product_id=q.id, position=pos))
                q.last_used_on = run_date
                session.add(q)
                used_today.add(q.id)
            made += 1
        created[ch.code] = made
        if made < need:
            short[ch.code] = need - made
    session.commit()
    return DayPlan(run_date=run_date, created=created, short=short)
