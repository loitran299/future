"""Nghiệp vụ duyệt và đăng: danh sách video theo ngày/kênh, duyệt, bỏ, ghi URL bài, ghim comment.

Máy chỉ soạn sẵn; người bấm đăng và dán comment (content-rules, D6). Ở đây chỉ ghi lại
kết quả người làm để sau này đối soát theo subid.
"""

from datetime import date, datetime, timezone
from pathlib import Path

from sqlmodel import Session, select

from backend.content.platforms import get_platform
from backend.core.config import Settings
from backend.core.models import AffiliateLink, Channel, Post, Product, Video, VideoItem, VideoStatus

REJECT_REASONS = ["sai sản phẩm", "hình lỗi", "giọng lỗi", "phụ đề sai", "nhàm", "khác"]
FILES = {"video.mp4", "thumb.jpg"}


class ReviewError(ValueError):
    """Thao tác không hợp lệ với trạng thái hiện tại của video."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def video_dir(settings: Settings, video: Video) -> Path | None:
    if not video.workdir:
        return None
    wd = Path(video.workdir)
    return wd if wd.is_absolute() else settings.output_dir / wd


def list_day(session: Session, settings: Settings, run_date: date, channel_code: str | None = None) -> list[dict]:
    """Mọi video của ngày (lọc theo kênh nếu có), kèm caption/comment đã soạn và bài đã đăng."""
    q = (
        select(Video, AffiliateLink, Product, Channel)
        .join(AffiliateLink, AffiliateLink.video_id == Video.id)
        .join(Product, Product.id == Video.product_id)
        .join(Channel, Channel.id == Video.channel_id)
        .where(Video.run_date == run_date)
    )
    if channel_code:
        q = q.where(Channel.code == channel_code)
    posts = {p.video_id: p for p in session.exec(select(Post).join(Video, Video.id == Post.video_id).where(Video.run_date == run_date))}
    extra_names: dict[int, list[str]] = {}
    for it, p in session.exec(
        select(VideoItem, Product).join(Product, Product.id == VideoItem.product_id).join(Video, Video.id == VideoItem.video_id)
        .where(Video.run_date == run_date).order_by(VideoItem.position)
    ):
        extra_names.setdefault(it.video_id, []).append(p.name)
    items = []
    for v, link, pr, ch in session.exec(q.order_by(Channel.code, Video.id)).all():
        wd = video_dir(settings, v)
        post = posts.get(v.id)
        pf = get_platform(ch.platform)
        items.append({
            "video_id": v.id,
            "status": str(v.status),
            "channel": ch.code,
            "platform": ch.platform,
            "platform_name": pf.name,
            "link_hint": pf.link_hint,
            "ai_label": pf.ai_label,
            "post_slot": v.post_slot,
            "dup_of": v.dup_of,
            "product": " · ".join([pr.name, *extra_names.get(v.id, [])]),
            "kind": v.kind,
            "n_products": 1 + len(extra_names.get(v.id, [])),
            "price_vnd": pr.price_vnd,
            "product_url": pr.url,
            "subid": link.subid,
            "short_link": link.short_link,
            "template": v.template,
            "caption": _read(wd / "caption.txt") if wd else "",
            "comment": _read(wd / "comment.txt") if wd else "",
            "has_video": bool(wd and (wd / "video.mp4").is_file()),
            "error": v.error or "",
            "reject_reason": v.reject_reason,
            "post_url": post.url if post else "",
            "ai_labeled": bool(post and post.ai_labeled),
            "comment_pinned": bool(post and post.comment_pinned),
        })
    # theo giờ đăng để người đăng làm lần lượt từ sáng tới tối; chưa có giờ thì xếp cuối
    items.sort(key=lambda it: (it["post_slot"] or "99:99", it["channel"], it["video_id"]))
    return items


def media_file(session: Session, settings: Settings, video_id: int, name: str) -> Path:
    """Đường dẫn file của video (chỉ cho phép video.mp4 và thumb.jpg)."""
    if name not in FILES:
        raise ReviewError(f"Không có file {name}.")
    v = _get(session, video_id)
    wd = video_dir(settings, v)
    path = wd / name if wd else None
    if path is None or not path.is_file():
        raise ReviewError(f"Video v{video_id} chưa có {name}.")
    return path


def _get(session: Session, video_id: int) -> Video:
    v = session.get(Video, video_id)
    if v is None:
        raise ReviewError(f"Không có video v{video_id}.")
    return v


def _save(session: Session, v: Video) -> Video:
    v.updated_at = _now()
    session.add(v)
    session.commit()
    session.refresh(v)
    return v


def approve(session: Session, video_id: int) -> Video:
    v = _get(session, video_id)
    if v.status not in (VideoStatus.QUEUED, VideoStatus.REJECTED, VideoStatus.APPROVED):
        raise ReviewError(f"Video v{video_id} đang '{v.status}', chỉ duyệt được video trong hàng chờ.")
    v.status, v.reject_reason = VideoStatus.APPROVED, ""
    return _save(session, v)


def reject(session: Session, video_id: int, reason: str) -> Video:
    v = _get(session, video_id)
    if v.status not in (VideoStatus.QUEUED, VideoStatus.APPROVED, VideoStatus.REJECTED):
        raise ReviewError(f"Video v{video_id} đang '{v.status}', không bỏ được.")
    reason = reason.strip()
    if not reason:
        raise ReviewError("Cần chọn lý do bỏ.")
    v.status, v.reject_reason = VideoStatus.REJECTED, reason[:200]
    return _save(session, v)


def mark_posted(session: Session, video_id: int, url: str, ai_labeled: bool = False) -> Post:
    """Ghi URL bài đã đăng tay; video chuyển `posted`. Dán lại URL khác thì sửa URL.

    Lần đầu phải xác nhận đã bật nhãn nội dung AI (luật và quy định nền tảng, xem platform-rules).
    """
    v = _get(session, video_id)
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        raise ReviewError("URL bài phải bắt đầu bằng http:// hoặc https://")
    if v.status not in (VideoStatus.QUEUED, VideoStatus.APPROVED, VideoStatus.POSTED):
        raise ReviewError(f"Video v{video_id} đang '{v.status}', cần duyệt trước khi đăng.")
    post = session.exec(select(Post).where(Post.video_id == v.id)).first() or Post(video_id=v.id, channel_id=v.channel_id)
    post.ai_labeled = post.ai_labeled or ai_labeled
    if not post.ai_labeled:
        raise ReviewError("Cần tích 'Đã bật nhãn AI' trước khi lưu bài đăng.")
    post.url = url[:500]
    session.add(post)
    v.status = VideoStatus.POSTED
    _save(session, v)
    session.refresh(post)
    return post


def set_comment_pinned(session: Session, video_id: int, pinned: bool = True) -> Post:
    post = session.exec(select(Post).where(Post.video_id == video_id)).first()
    if post is None:
        raise ReviewError(f"Video v{video_id} chưa có URL bài; dán URL bài trước khi đánh dấu ghim comment.")
    post.comment_pinned = pinned
    session.add(post)
    session.commit()
    session.refresh(post)
    return post


def day_summary(session: Session, run_date: date) -> dict[str, dict[str, int]]:
    """Số video theo kênh và trạng thái: {kênh: {trạng thái: số}}."""
    out: dict[str, dict[str, int]] = {}
    rows = session.exec(
        select(Channel.code, Video.status).join(Channel, Channel.id == Video.channel_id).where(Video.run_date == run_date)
    ).all()
    for code, status in rows:
        d = out.setdefault(code, {})
        d[str(status)] = d.get(str(status), 0) + 1
    return out
