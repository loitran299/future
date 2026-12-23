"""Chạy đêm: đối soát → săn sản phẩm → kiểm tra máy → kế hoạch → short link → làm video → hàng chờ → báo Telegram.

Dùng chung cho `aff night` (Task Scheduler) và nút trên trang Vận hành. Các bước gọi Shopee Open API
chỉ chạy khi đã cấu hình AppID/Secret; bước nào lỗi thì ghi lại và làm tiếp bằng dữ liệu đang có.
"""

import time
from collections.abc import Callable
from datetime import date

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from backend.core.config import Settings
from backend.core.models import Channel, Video, VideoStatus
from backend.links.auto import create_short_links
from backend.links.files import export_daily_links, export_to_convert
from backend.ops.doctor import format_checks, run_doctor
from backend.pipeline.planner import plan_day
from backend.pipeline.runner import Providers, queue_ready, run_day
from backend.reconcile.report import apply_feedback
from backend.reconcile.sync import sync_commissions
from backend.review.service import day_summary
from backend.shopee.client import ShopeeClient, make_client
from backend.sourcing.openapi_source import hunt_products

Say = Callable[[str], None]


class NotReady(RuntimeError):
    """Máy chưa sẵn sàng (có mục LỖI trong kiểm tra máy)."""


def muse_providers(s: Settings, engine: Engine) -> Callable[[], Providers]:
    from backend.providers.muse import MuseClient
    from backend.providers.usage import db_recorder

    def make() -> Providers:
        c = MuseClient(s.muse_base_url, s.muse_api_key, s.muse_timeout_s, recorder=db_recorder(engine))
        return Providers(llm=c, video=c, tts=c, vlm=c if s.qc_min_score > 0 else None)

    return make


def notify(s: Settings, text: str, say: Say = print) -> bool:
    """Gửi Telegram nếu đã cấu hình; lỗi gửi chỉ ghi lại, không làm hỏng lần chạy."""
    if not (s.telegram_bot_token and s.telegram_chat_id):
        return False
    from backend.reconcile.notify import send_telegram

    try:
        send_telegram(s.telegram_bot_token, s.telegram_chat_id, text)
        return True
    except Exception as e:  # noqa: BLE001
        say(f"Không gửi được Telegram: {type(e).__name__}")  # không in chi tiết vì URL lỗi có thể chứa token
        return False


def plan(engine: Engine, s: Settings, day: date, say: Say, client: ShopeeClient | None = None) -> int:
    """Lên kế hoạch ngày, tạo short link (nếu có Open API) và xuất file link. Trả số video mới."""
    out = s.output_dir / f"{day:%Y-%m-%d}"
    with Session(engine) as ses:
        res = plan_day(ses, day, s)
        say(f"Lên kế hoạch: {res.total} video mới" + (f"; thiếu sản phẩm ở {', '.join(res.short)}" if res.short else "") + ".")
        if client:
            make_links(ses, day, say, client)
        conv = export_to_convert(ses, day, out)
        export_daily_links(ses, day, out)
    if conv:
        say(f"Còn subid chưa có short link: {conv}")
    return res.total


def make_links(ses: Session, day: date, say: Say, client: ShopeeClient) -> None:
    made, failed = create_short_links(ses, day, client, say)
    say(f"Short link: tạo {made}" + (f", lỗi {failed}" if failed else "") + ".")


def refresh_data(engine: Engine, s: Settings, say: Say, client: ShopeeClient) -> list[str]:
    """Kéo hoa hồng mới (để cập nhật điểm) rồi săn sản phẩm. Trả danh sách lỗi."""
    errors = []
    with Session(engine) as ses:
        for name, fn in (("đối soát", lambda: sync(ses, s, say, client)), ("săn sản phẩm", lambda: hunt(ses, s, say, client))):
            try:
                fn()
            except Exception as e:  # noqa: BLE001 - lỗi Shopee không được làm hỏng đêm sản xuất
                ses.rollback()
                errors.append(f"{name}: {str(e)[:200]}")
                say(f"Bước {name} lỗi, làm tiếp với dữ liệu đang có: {e}")
    return errors


def sync(ses: Session, s: Settings, say: Say, client: ShopeeClient, days: int = 60) -> None:
    res = sync_commissions(ses, client, days)
    winners = apply_feedback(ses, s)
    say(f"Đối soát: {res.rows} dòng đơn hàng, {res.matched} khớp subid, {winners} sản phẩm có đơn.")


def hunt(ses: Session, s: Settings, say: Say, client: ShopeeClient) -> None:
    added, updated = hunt_products(ses, client, s, say)
    say(f"Săn sản phẩm: thêm {added}, cập nhật {updated}.")


def run_night(
    engine: Engine, s: Settings, day: date, *, workers: int | None = None, with_plan: bool = True,
    make_providers: Callable[[], Providers] | None = None, check: bool = True, say: Say = print,
    should_stop: Callable[[], bool] = lambda: False, client: ShopeeClient | None = None,
) -> dict[str, int]:
    started = time.monotonic()
    client = client or make_client(s)
    say(f"Bắt đầu chạy đêm cho ngày {day}.")
    problems: list[str] = []
    if client and with_plan:
        problems = refresh_data(engine, s, say, client)
    if check:
        bad = [c for c in run_doctor(engine, s) if c.level == "fail"]
        if bad:
            notify(s, f"❌ Chạy đêm {day:%d/%m} KHÔNG chạy:\n" + format_checks(bad), say)
            raise NotReady("Dừng vì máy chưa sẵn sàng:\n" + format_checks(bad))
    try:
        if with_plan and not should_stop():
            plan(engine, s, day, say, client)
        queue_ready(engine, day, s)
        counts = run_day(engine, day, s, make_providers or muse_providers(s, engine), workers=workers, log_fn=say, should_stop=should_stop)
        queued = queue_ready(engine, day, s)
    except Exception as e:
        say(f"Chạy đêm dừng vì lỗi: {e}")
        notify(s, f"❌ Chạy đêm {day:%d/%m} dừng giữa chừng: {str(e)[:500]}", say)
        raise
    mins = (time.monotonic() - started) / 60
    result = ", ".join(f"{k} {n}" for k, n in sorted(counts.items())) or "không có video nào cần làm"
    say(f"Kết quả: {result} ({mins:.0f} phút).")
    if queued:
        say(f"Thêm {queued} video vào hàng chờ.")
    with Session(engine) as ses:
        summary = day_summary(ses, day)
        failed = ses.exec(
            select(Video, Channel).join(Channel, Channel.id == Video.channel_id)
            .where(Video.run_date == day, Video.status == VideoStatus.FAILED)
        ).all()
        fail_lines = [f"v{v.id} {ch.code}: {(v.error or '')[:120]}" for v, ch in failed]
    for code, st in sorted(summary.items()):
        say(f"  {code}: " + ", ".join(f"{k} {n}" for k, n in sorted(st.items())))
    if counts.get("composed"):
        say("Video 'composed' chờ short link: nhập link trên UI duyệt (aff serve) hoặc aff import-links.")
    msg = f"{'⚠️' if fail_lines or problems else '✅'} Chạy đêm {day:%d/%m} xong sau {mins:.0f} phút: {result}."
    if problems:
        msg += "\nShopee API: " + "; ".join(problems)
    if fail_lines:
        msg += f"\nLỗi ({len(fail_lines)}):\n" + "\n".join(fail_lines[:10])
    notify(s, msg, say)
    return counts


def resume_status(output_dir, video: Video) -> VideoStatus:
    """Bước nên làm lại của video failed, dựa vào file đã có trong thư mục video."""
    wd = output_dir / video.workdir if video.workdir else None
    for name, status in (("video.mp4", VideoStatus.COMPOSED), ("media.json", VideoStatus.MEDIA_READY), ("script.json", VideoStatus.SCRIPTED)):
        if wd and (wd / name).exists():
            return status
    return VideoStatus.PLANNED


def reset_failed(engine: Engine, s: Settings, day: date) -> int:
    """Đưa video failed của ngày về bước đang dở để làm lại."""
    with Session(engine) as ses:
        failed = ses.exec(select(Video).where(Video.run_date == day, Video.status == VideoStatus.FAILED)).all()
        for v in failed:
            v.status, v.attempts = resume_status(s.output_dir, v), 0
            ses.add(v)
        ses.commit()
        return len(failed)
