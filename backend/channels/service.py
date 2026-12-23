"""Thêm/sửa kênh và nhật ký vi phạm; dùng chung cho CLI và trang Vận hành."""

from datetime import date, timedelta

from sqlmodel import Session, select

from backend.compose.styles import STYLES
from backend.content.platforms import parse_hours
from backend.core.config import Settings
from backend.core.models import Channel, Violation
from backend.links.subid import valid_channel_code

VIOLATION_KINDS = ["nhắc nhở", "giảm đề xuất", "gỡ video", "khóa tính năng", "khóa kênh"]
FIELDS = {"platform", "name", "niche", "keywords", "daily_quota", "post_hours", "started_on", "video_style", "voice_style", "enabled"}


class ChannelError(ValueError):
    pass


def save_channel(session: Session, code: str, **fields) -> Channel:
    """Thêm hoặc sửa kênh; chỉ đổi các trường được truyền."""
    if not valid_channel_code(code):
        raise ChannelError("Mã kênh phải gồm 2–16 chữ thường hoặc số, không dấu, không khoảng trắng.")
    if unknown := set(fields) - FIELDS:
        raise ChannelError(f"Trường không có: {', '.join(sorted(unknown))}")
    ch = session.exec(select(Channel).where(Channel.code == code)).first()
    if ch is None:
        if not fields.get("platform"):
            raise ChannelError("Kênh mới cần chọn nền tảng.")
        ch = Channel(code=code, platform=fields["platform"])
    style = fields.get("video_style")
    if style and style not in STYLES:
        raise ChannelError(f"Phong cách không có. Chọn: {', '.join(STYLES)}")
    if not 0 <= fields.get("daily_quota", 0) <= 10:
        raise ChannelError("Số bài mỗi ngày từ 0 tới 10.")
    if fields.get("post_hours"):
        hours = parse_hours(fields["post_hours"])
        if not hours:
            raise ChannelError('Giờ đăng ghi dạng "11:30, 19:00".')
        fields["post_hours"] = ",".join(hours)
    for k, v in fields.items():
        setattr(ch, k, v.strip() if isinstance(v, str) else v)
    session.add(ch)
    session.commit()
    session.refresh(ch)
    return ch


def add_violation(session: Session, settings: Settings, code: str, kind: str, note: str = "", pause_days: int = 0,
                  on: date | None = None) -> Channel:
    """Ghi vi phạm và tự giảm nhịp: nghỉ `pause_days` ngày, rồi 1 video/ngày cho tới hết `violation_slow_days`."""
    ch = session.exec(select(Channel).where(Channel.code == code)).first()
    if ch is None:
        raise ChannelError(f"Không có kênh {code}.")
    if kind not in VIOLATION_KINDS:
        raise ChannelError(f"Loại vi phạm là một trong: {', '.join(VIOLATION_KINDS)}")
    if not 0 <= pause_days <= 365:
        raise ChannelError("Số ngày nghỉ từ 0 tới 365.")
    on = on or date.today()
    session.add(Violation(channel_id=ch.id, happened_on=on, kind=kind, note=note.strip()[:500]))
    slow = on + timedelta(days=pause_days + settings.violation_slow_days)
    ch.slow_until = max(ch.slow_until or slow, slow)
    if pause_days:
        paused = on + timedelta(days=pause_days)
        ch.paused_until = max(ch.paused_until or paused, paused)
    session.add(ch)
    session.commit()
    session.refresh(ch)
    return ch


def resume_channel(session: Session, code: str) -> Channel:
    """Bỏ tạm nghỉ và giảm nhịp (nhật ký vi phạm vẫn giữ)."""
    ch = session.exec(select(Channel).where(Channel.code == code)).first()
    if ch is None:
        raise ChannelError(f"Không có kênh {code}.")
    ch.paused_until = ch.slow_until = None
    session.add(ch)
    session.commit()
    session.refresh(ch)
    return ch
