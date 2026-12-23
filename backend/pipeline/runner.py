"""Chạy các bước sản xuất cho từng video (docs/wiki/workflows/daily-run.md bước 3–6).

planned/link_ready → script → scripted → media → media_ready → compose → composed
→ queue (cần short link) → queued.

Mỗi bước thành công thì lưu trạng thái ngay, nên tắt máy giữa chừng chạy lại sẽ tiếp từ
bước dở. Lỗi: tăng `attempts`, ghi `error`; quá `max_attempts` thì `failed`.
"""

import logging
import threading
import time
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from backend.compose.styles import style_for
from backend.compose.video import ComposeOptions, compose, pick_music
from backend.content.platforms import format_caption, get_platform, parse_hours, spread_slots
from backend.content.templates import BY_KEY
from backend.content.script import Script, video_extras, write_script
from backend.pipeline.planner import effective_quota
from backend.core.config import Settings
from backend.core.models import AffiliateLink, Channel, Product, Video, VideoItem, VideoStatus
from backend.media.generate import Media, make_media, reset_video_block
from backend.media.ffmpeg import FFmpegError
from backend.ops.dedup import find_similar, frame_hash
from backend.ops.lock import run_lock
from backend.ops.qc import check_video
from backend.providers.base import LLMProvider, TTSProvider, VideoGenProvider, VLMProvider

log = logging.getLogger(__name__)

TODO = (VideoStatus.PLANNED, VideoStatus.LINK_READY, VideoStatus.SCRIPTED, VideoStatus.MEDIA_READY, VideoStatus.COMPOSED)


@dataclass
class Providers:
    llm: LLMProvider
    video: VideoGenProvider
    tts: TTSProvider
    vlm: VLMProvider | None


@dataclass
class Gates:
    """Giới hạn đồng thời tách riêng: chờ Muse không chiếm chỗ của FFmpeg và ngược lại."""

    muse: AbstractContextManager = field(default_factory=nullcontext)
    render: AbstractContextManager = field(default_factory=nullcontext)
    should_stop: Callable[[], bool] = lambda: False


def workdir_for(settings: Settings, video: Video, channel: Channel) -> Path:
    return settings.output_dir / f"{video.run_date:%Y-%m-%d}" / channel.code / f"v{video.id}"


def _finish_queue(workdir: Path, script: Script, link: AffiliateLink, platform: str = "", ad_tag: str = "",
                  items: list[tuple[str, str]] | None = None) -> None:
    """File để người đăng: link, comment (lời mời + link), caption + hashtag theo nền tảng.

    `items`: (tên, short link) của mọi sản phẩm khi là video nhiều sản phẩm; comment liệt kê từng món.
    """
    pf = get_platform(platform)
    if items:
        links = [u for _, u in items]
        body = "\n".join(f"{k}. {name[:60]}: {u}" for k, (name, u) in enumerate(items, 1))
    else:
        links, body = [link.short_link], link.short_link
    (workdir / "link.txt").write_text("\n".join(links) + "\n", encoding="utf-8")
    (workdir / "comment.txt").write_text(f"{script.comment}\n{body}\n", encoding="utf-8")
    (workdir / "caption.txt").write_text(format_caption(script.caption, script.hashtags, pf, ad_tag), encoding="utf-8")


def _image_urls(product: Product, extras: list[Product]) -> list[str]:
    """Ảnh cho bước hình: video nhiều sản phẩm thì xen kẽ ảnh của từng món (ảnh 1 của mỗi món trước)."""
    lists = [[u for u in p.image_urls.split("\n") if u] for p in [product, *extras]]
    out = []
    for k in range(max(map(len, lists), default=0)):
        out += [lst[k] for lst in lists if k < len(lst)]
    return out


def _multi_price(product: Product, extras: list[Product]) -> str:
    prices = [p.price_vnd for p in [product, *extras] if p.price_vnd]
    n = 1 + len(extras)
    return f"{n} món chỉ từ {min(prices):,}đ".replace(",", ".") if prices else f"Top {n} món"


def item_links(session: Session, video: Video, link: AffiliateLink | None) -> list[tuple[str, str]] | None:
    """Video nhiều sản phẩm: [(tên, short link)] theo thứ tự nếu đủ link mọi món; None nếu còn thiếu.
    Video thường: [] (đủ khi có short link chính)."""
    if link is None or not link.short_link:
        return None
    rows = session.exec(
        select(VideoItem, Product).join(Product, Product.id == VideoItem.product_id)
        .where(VideoItem.video_id == video.id).order_by(VideoItem.position)
    ).all()
    if not rows:
        return []
    if any(not it.short_link for it, _ in rows):
        return None
    main = session.get(Product, video.product_id)
    return [(main.name, link.short_link), *[(p.name, it.short_link) for it, p in rows]]


def channel_hours(channel: Channel) -> tuple[str, ...]:
    return parse_hours(channel.post_hours) or get_platform(channel.platform).golden_hours


def assign_slot(session: Session, video: Video, channel: Channel, quota: int | None = None) -> str:
    """Giờ đăng của video: rải đều các video của kênh trong ngày theo giờ vàng (thứ tự theo id)."""
    ids = list(session.exec(
        select(Video.id).where(Video.channel_id == channel.id, Video.run_date == video.run_date).order_by(Video.id)
    ).all())
    slots = spread_slots(channel_hours(channel), max(len(ids), channel.daily_quota if quota is None else quota))
    rank = ids.index(video.id) if video.id in ids else len(ids)
    return slots[min(rank, len(slots) - 1)] if slots else ""


def process_video(engine: Engine, video_id: int, settings: Settings, p: Providers, log_fn: Callable[[str], None] = print,
                  gates: Gates | None = None) -> VideoStatus:
    gates = gates or Gates()
    with Session(engine) as s:
        v = s.get(Video, video_id)
        ch = s.get(Channel, v.channel_id)
        product = s.get(Product, v.product_id)
        link = s.exec(select(AffiliateLink).where(AffiliateLink.video_id == v.id)).first()
        wd = workdir_for(settings, v, ch)
        v.workdir = str(wd.relative_to(settings.output_dir)) if wd.is_relative_to(settings.output_dir) else str(wd)
        s.add(v)
        s.commit()  # ghi ngay để không còn thay đổi chờ flush khi vào bước dài
        tag = f"[{ch.code} v{v.id}]"

        def step(name: str, fn: Callable[[], VideoStatus], gate: AbstractContextManager | None = None) -> bool:
            # Thử lại ngay trong lần chạy này (Muse hay lỗi thoáng qua, vd không trả âm thanh),
            # để chạy đêm không bỏ dở video tới tận đêm sau. Hết lượt thì video `failed`.
            while True:
                try:
                    with gate or nullcontext():
                        # người bấm Dừng khi video còn đang chờ tới lượt: giữ nguyên bước, lần sau làm tiếp
                        if gate is not None and gates.should_stop():
                            return False
                        # Không autoflush trong lúc gọi Muse (có thể mất vài phút): nếu flush giữa chừng,
                        # SQLite giữ khóa ghi suốt bước đó và các video song song bị "database is locked".
                        with s.no_autoflush:
                            status = fn()
                    v.status = status
                    v.attempts, v.error = 0, None
                    ok = True
                except Exception as e:  # noqa: BLE001 - mọi lỗi của một bước đều ghi lại để thử lại sau
                    v.attempts += 1
                    v.error = f"{name}: {e}"[:1000]
                    if v.attempts >= settings.max_attempts:
                        v.status = VideoStatus.FAILED
                    log_fn(f"{tag} lỗi ở bước {name} (lần {v.attempts}): {e}")
                    ok = False
                v.updated_at = datetime.now(timezone.utc)
                s.add(v)
                s.commit()
                if ok or v.status == VideoStatus.FAILED:
                    return ok
                time.sleep(settings.retry_wait_s * 2 ** (v.attempts - 1))

        if v.status in (VideoStatus.PLANNED, VideoStatus.LINK_READY):
            n = settings.ai_clips
            if not step("kịch bản", lambda: (write_script(s, p.llm, v, wd, max(n, 1), settings.hook_variants, settings.sale_lead_days),
                                     VideoStatus.SCRIPTED)[1], gates.muse):
                return v.status
            log_fn(f"{tag} xong kịch bản ({v.template})")

        if v.status == VideoStatus.SCRIPTED:
            script = Script.load(wd / "script.json")

            def media_step():
                make_media(
                    script, _image_urls(product, video_extras(s, v.id)), wd, p.video, p.tts, p.vlm,
                    ai_clips=settings.ai_clips, clip_seconds=settings.clip_seconds, qc_min_score=settings.qc_min_score,
                    voice_style=ch.voice_style or settings.voice_style,
                )
                return VideoStatus.MEDIA_READY

            if not step("hình + giọng", media_step, gates.muse):
                return v.status
            log_fn(f"{tag} xong hình + giọng")

        if v.status == VideoStatus.MEDIA_READY:
            script, media = Script.load(wd / "script.json"), Media.load(wd / "media.json")
            opts = ComposeOptions(
                width=settings.video_width, height=settings.video_height, clip_seconds=settings.clip_seconds,
                font_name=settings.font_name, music=pick_music(settings.music_dir, v.id, BY_KEY[v.template].mood if v.template in BY_KEY else ""), music_volume=settings.music_volume,
                cta_text=get_platform(ch.platform).cta, style=style_for(ch.video_style, ch.code), word_subs=settings.word_subs,
            )
            extras = video_extras(s, v.id)
            price_text = _multi_price(product, extras) if extras else None
            def compose_step():
                out = compose(wd, script, media, product.price_vnd, opts, price_text)
                if settings.qc_video:
                    res = check_video(out, settings.video_width, settings.video_height)
                    if not res.ok:
                        raise RuntimeError("video không đạt: " + "; ".join(res.problems))
                if settings.dedup_check:
                    try:
                        v.frame_hash = frame_hash(out)
                        twin = find_similar(s, v, v.frame_hash)
                        v.dup_of = twin.id if twin else None
                    except FFmpegError as e:  # không chặn video vì lỗi lấy mã
                        log.warning("v%s: không tính được mã khung hình: %s", v.id, e)
                return VideoStatus.COMPOSED

            if not step("ghép video", compose_step, gates.render):
                return v.status
            log_fn(f"{tag} xong video: {wd / 'video.mp4'}")

        items = item_links(s, v, link) if v.status == VideoStatus.COMPOSED else None
        if v.status == VideoStatus.COMPOSED and items is not None:
            script = Script.load(wd / "script.json")
            v.post_slot = assign_slot(s, v, ch, effective_quota(ch, v.run_date, settings))
            step("hàng chờ", lambda: (_finish_queue(wd, script, link, ch.platform, settings.ad_tag, items), VideoStatus.QUEUED)[1])
        return v.status


def run_day(
    engine: Engine,
    run_date: date,
    settings: Settings,
    make_providers: Callable[[], Providers],
    *,
    workers: int | None = None,
    limit: int | None = None,
    video_ids: list[int] | None = None,
    log_fn: Callable[[str], None] = print,
    should_stop: Callable[[], bool] = lambda: False,
) -> dict[str, int]:
    """Làm mọi video chưa xong của ngày. Trả số video theo trạng thái.

    `workers` video gọi Muse cùng lúc, thêm `render_concurrency` video ghép cùng lúc. Mỗi lúc chỉ một
    lần chạy (khóa file), để chạy đêm và nút trên web không làm trùng một video.
    """
    with run_lock(settings.data_dir):
        return _run_day(engine, run_date, settings, make_providers, workers, limit, video_ids, log_fn, should_stop)


def _run_day(engine, run_date, settings, make_providers, workers, limit, video_ids, log_fn, should_stop) -> dict[str, int]:
    reset_video_block()  # mỗi lần chạy thử lại tạo video AI, phòng Muse đã mở lại
    with Session(engine) as s:
        q = select(Video.id).where(Video.status.in_(TODO))
        q = q.where(Video.id.in_(video_ids)) if video_ids else q.where(Video.run_date == run_date)
        ids = list(s.exec(q.order_by(Video.id)).all())
    if limit:
        ids = ids[:limit]
    log_fn(f"Có {len(ids)} video cần làm.")
    counts: dict[str, int] = {}
    n_muse, n_render = max(1, workers or settings.workers), max(1, settings.render_concurrency)
    gates = Gates(threading.BoundedSemaphore(n_muse), threading.BoundedSemaphore(n_render), should_stop)
    with ThreadPoolExecutor(max_workers=n_muse + n_render) as pool:
        futs = [pool.submit(process_video, engine, vid, settings, make_providers(), log_fn, gates) for vid in ids]
        for f in as_completed(futs):
            st = str(f.result())
            counts[st] = counts.get(st, 0) + 1
    return counts


def queue_ready(engine: Engine, run_date: date, settings: Settings) -> int:
    """Đưa video `composed` đã có short link vào hàng chờ (không cần gọi Muse).

    Dùng sau khi nhập short link (CLI `import-links` hoặc nút nhập link trên UI), vì đêm
    chạy `make` thường xong video trước khi có link. Trả số video vừa vào hàng chờ.
    """
    n = 0
    with Session(engine) as s:
        rows = s.exec(
            select(Video, AffiliateLink)
            .join(AffiliateLink, AffiliateLink.video_id == Video.id)
            .where(Video.run_date == run_date, Video.status == VideoStatus.COMPOSED, AffiliateLink.short_link != "")
        ).all()
        for v, link in rows:
            wd = Path(v.workdir)
            wd = wd if wd.is_absolute() else settings.output_dir / wd
            items = item_links(s, v, link)
            if items is None:  # video nhiều sản phẩm còn thiếu link của món nào đó
                continue
            try:
                ch = s.get(Channel, v.channel_id)
                _finish_queue(wd, Script.load(wd / "script.json"), link, ch.platform, settings.ad_tag, items)
                v.post_slot = assign_slot(s, v, ch, effective_quota(ch, v.run_date, settings))
            except (OSError, ValueError, TypeError) as e:
                log.warning("v%s: không đưa vào hàng chờ được: %s", v.id, e)
                continue
            v.status, v.updated_at = VideoStatus.QUEUED, datetime.now(timezone.utc)
            s.add(v)
            n += 1
        s.commit()
    return n
