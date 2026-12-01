"""Lên kế hoạch một ngày: chọn sản phẩm cho từng kênh, tạo video + subid.

Quy tắc (docs/wiki/workflows/daily-run.md bước 1–2):
- mỗi kênh đang bật nhận tối đa `daily_quota` video;
- kênh có `niche` chỉ nhận sản phẩm có `category` chứa niche (không phân biệt hoa thường);
- không lặp sản phẩm giữa các kênh trong cùng ngày, và bỏ sản phẩm đã dùng trong `reuse_after_days` ngày;
- sản phẩm điểm 0 (ngoài khoảng giá) bị bỏ.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlmodel import Session, select

from backend.core.config import Settings
from backend.core.models import AffiliateLink, Channel, Product, Video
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
    """Số bài/ngày của kênh; kênh còn trong thời gian nuôi (warmup) thì bị giới hạn."""
    start = channel.started_on or channel.created_at.date()
    if (run_date - start).days < settings.warmup_days:
        return min(channel.daily_quota, settings.warmup_quota)
    return channel.daily_quota


def plan_day(session: Session, run_date: date, settings: Settings) -> DayPlan:
    channels = session.exec(select(Channel).where(Channel.enabled == True).order_by(Channel.id)).all()  # noqa: E712
    cutoff = run_date - timedelta(days=settings.reuse_after_days)
    winner_cutoff = run_date - timedelta(days=min(settings.winner_reuse_days, settings.reuse_after_days))
    products = session.exec(select(Product).where(Product.score > 0).order_by(Product.score.desc(), Product.id)).all()

    used_today = set(session.exec(select(Video.product_id).where(Video.run_date == run_date)).all())
    created: dict[str, int] = {}
    short: dict[str, int] = {}

    for ch in channels:
        have = len(session.exec(select(Video.id).where(Video.run_date == run_date, Video.channel_id == ch.id)).all())
        need = max(effective_quota(ch, run_date, settings) - have, 0)
        made = 0
        for p in products:
            if made >= need:
                break
            if p.id in used_today or not _matches(ch.niche, p.category):
                continue
            if p.last_used_on and p.last_used_on != run_date:
                # sản phẩm đã ra đơn được làm lại sớm hơn (biến thể mới cho kênh khác/mẫu khác)
                if p.last_used_on > (winner_cutoff if p.orders > 0 else cutoff):
                    continue
            video = Video(product_id=p.id, channel_id=ch.id, run_date=run_date)
            session.add(video)
            session.flush()
            session.add(AffiliateLink(video_id=video.id, product_id=p.id, subid=make_subid(ch.code, run_date, video.id)))
            p.last_used_on = run_date
            session.add(p)
            used_today.add(p.id)
            made += 1
        created[ch.code] = made
        if made < need:
            short[ch.code] = need - made
    session.commit()
    return DayPlan(run_date=run_date, created=created, short=short)
