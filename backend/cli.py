"""Điểm vào dòng lệnh: `aff <lệnh>`. Chạy `aff -h` để xem danh sách."""

import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from backend.core.config import get_settings

PROBE_PROMPTS = {
    "chat": "Viết 1 câu hook 10 từ cho video review nồi chiên không dầu. Trả JSON {\"hook\": \"...\"}",
    "image": "Ảnh sản phẩm nồi chiên không dầu đặt trên bàn bếp sáng sủa, phong cách quảng cáo, dọc 9:16",
    "video": "Máy quay chậm lia quanh sản phẩm, ánh sáng mềm, sản phẩm giữ nguyên hình dạng và màu sắc",
    "speech": "Xin chào cả nhà, hôm nay mình review chiếc nồi chiên không dầu đang giảm giá trên Shopee nhé.",
}


def _engine():
    from backend.core.db import init_db, make_engine

    engine = make_engine()
    init_db(engine)
    return engine


def _day(text: str | None) -> date:
    return date.fromisoformat(text) if text else date.today()


def _resume_status(output_dir: Path, video):
    """Bước nên làm lại của video failed, dựa vào file đã có trong thư mục video."""
    from backend.core.models import VideoStatus

    wd = output_dir / video.workdir if video.workdir else None
    if wd and (wd / "video.mp4").exists():
        return VideoStatus.COMPOSED
    if wd and (wd / "media.json").exists():
        return VideoStatus.MEDIA_READY
    if wd and (wd / "script.json").exists():
        return VideoStatus.SCRIPTED
    return VideoStatus.PLANNED


def _muse_providers(s, engine):
    from backend.pipeline.runner import Providers
    from backend.providers.muse import MuseClient
    from backend.providers.usage import db_recorder

    def make():
        c = MuseClient(s.muse_base_url, s.muse_api_key, s.muse_timeout_s, recorder=db_recorder(engine))
        return Providers(llm=c, video=c, tts=c, vlm=c if s.qc_min_score > 0 else None)

    return make


def _notify(s, text: str) -> bool:
    """Gửi Telegram nếu đã cấu hình; lỗi gửi chỉ in ra, không làm hỏng lệnh."""
    if not (s.telegram_bot_token and s.telegram_chat_id):
        return False
    from backend.reconcile.notify import send_telegram

    try:
        send_telegram(s.telegram_bot_token, s.telegram_chat_id, text)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"Không gửi được Telegram: {e}")
        return False


def _night(s, day: date, workers: int | None, plan: bool = True, make_providers=None, check: bool = True) -> dict[str, int]:
    """Chạy đêm cho một ngày; in nhật ký có giờ để Task Scheduler ghi ra file.

    Trước khi chạy: kiểm tra máy (như `aff doctor`), có lỗi thì báo Telegram và dừng.
    Xong (hoặc lỗi giữa chừng): gửi tóm tắt qua Telegram nếu đã cấu hình.
    """
    import logging
    import time

    from sqlmodel import Session, select

    from backend.core.models import Channel, Video, VideoStatus
    from backend.links.files import export_daily_links, export_to_convert
    from backend.ops.doctor import format_checks, run_doctor
    from backend.pipeline.planner import plan_day
    from backend.pipeline.runner import queue_ready, run_day
    from backend.review.service import day_summary

    logging.basicConfig(level=logging.WARNING, format="%(message)s")

    def say(msg: str) -> None:
        print(f"{datetime.now():%H:%M:%S} {msg}", flush=True)

    started = time.monotonic()
    engine = _engine()
    out = s.output_dir / f"{day:%Y-%m-%d}"
    say(f"Bắt đầu chạy đêm cho ngày {day}.")
    if check:
        checks = run_doctor(engine, s)
        bad = [c for c in checks if c.level == "fail"]
        if bad:
            say("Dừng vì máy chưa sẵn sàng:\n" + format_checks(bad))
            _notify(s, f"❌ Chạy đêm {day:%d/%m} KHÔNG chạy:\n" + format_checks(bad))
            raise SystemExit(1)
    try:
        if plan:
            with Session(engine) as ses:
                res = plan_day(ses, day, s)
                conv = export_to_convert(ses, day, out)
                export_daily_links(ses, day, out)
            say(f"Lên kế hoạch: {res.total} video mới" + (f"; thiếu sản phẩm ở {', '.join(res.short)}" if res.short else "") + ".")
            if conv:
                say(f"Còn subid chưa có short link: {conv}")
        queue_ready(engine, day, s)
        counts = run_day(engine, day, s, make_providers or _muse_providers(s, engine), workers=workers, log_fn=say)
        queued = queue_ready(engine, day, s)
    except Exception as e:
        say(f"Chạy đêm dừng vì lỗi: {e}")
        _notify(s, f"❌ Chạy đêm {day:%d/%m} dừng giữa chừng: {str(e)[:500]}")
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
    icon = "⚠️" if fail_lines else "✅"
    msg = f"{icon} Chạy đêm {day:%d/%m} xong sau {mins:.0f} phút: {result}."
    if fail_lines:
        msg += f"\nLỗi ({len(fail_lines)}):\n" + "\n".join(fail_lines[:10])
    _notify(s, msg)
    return counts


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows: in được tiếng Việt
    p = argparse.ArgumentParser(prog="aff", description="Hệ thống affiliate Shopee tự động")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db", help="Tạo database và các bảng")

    ip = sub.add_parser("import-products", help="Nhập sản phẩm từ CSV (xuất từ Shopee Affiliate hoặc tự gõ)")
    ip.add_argument("file", type=Path)
    tp = sub.add_parser("products", help="Liệt kê sản phẩm điểm cao nhất")
    tp.add_argument("--top", type=int, default=20)

    ca = sub.add_parser("channel-add", help="Thêm hoặc sửa kênh đăng")
    ca.add_argument("code", help="mã ngắn 2–16 chữ thường/số, dùng trong subid, vd bep01")
    ca.add_argument("platform", help="shopee_video | tiktok | facebook | youtube | threads | ...")
    ca.add_argument("--name", default="")
    ca.add_argument("--niche", default="", help="ngành hàng, so khớp với cột ngành của sản phẩm")
    ca.add_argument("--quota", type=int, default=2, help="số bài tối đa mỗi ngày (mặc định 2)")
    ca.add_argument("--hours", default=None, help="giờ đăng, vd \"11:30,19:00,21:00\"; trống = giờ vàng của nền tảng")
    ca.add_argument("--started-on", default=None, help="ngày kênh bắt đầu đăng YYYY-MM-DD (tính thời gian nuôi kênh), mặc định ngày thêm")
    ca.add_argument("--style", default=None, help="phong cách hình: classic | boxed | clean | pop | news; trống = tự chọn theo mã kênh")
    ca.add_argument("--voice", default=None, help="giọng đọc riêng của kênh, vd \"giọng nam trầm, miền Bắc\"")
    ca.add_argument("--disable", action="store_true")
    sub.add_parser("channels", help="Liệt kê kênh")
    ck = sub.add_parser("channel-kit", help="Soạn bộ dựng kênh mới: tên, bio, ảnh đại diện, ảnh bìa, kế hoạch nuôi 14 ngày (cần muse-bridge)")
    ck.add_argument("code", help="mã kênh đã thêm bằng channel-add")
    ck.add_argument("--no-images", action="store_true", help="không tạo ảnh đại diện/ảnh bìa")

    pd = sub.add_parser("plan-day", help="Chọn sản phẩm cho từng kênh, tạo subid, xuất file link")
    pd.add_argument("--date", help="YYYY-MM-DD, mặc định hôm nay")
    il = sub.add_parser("import-links", help="Nhập short link đã tạo trên trang Shopee Affiliate (cột subid + short link)")
    il.add_argument("file", type=Path)
    il.add_argument("--date", help="ngày để xuất lại links_<ngày>.csv, mặc định hôm nay")

    mk = sub.add_parser("make", help="Làm video cho ngày: kịch bản → hình + giọng → ghép → hàng chờ (cần muse-bridge + ffmpeg)")
    mk.add_argument("--date", help="YYYY-MM-DD, mặc định hôm nay")
    mk.add_argument("--limit", type=int, help="chỉ làm N video đầu (để thử)")
    mk.add_argument("--video", type=int, action="append", help="chỉ làm video có id này (lặp lại được)")
    mk.add_argument("--workers", type=int, help="số video làm song song, mặc định AFF_WORKERS")
    mk.add_argument("--retry-failed", action="store_true", help="đưa video failed về bước đang dở để làm lại")
    nt = sub.add_parser("night", help="Chạy đêm: plan-day + make + đưa video có link vào hàng chờ (dùng với Task Scheduler)")
    nt.add_argument("--date", help="YYYY-MM-DD, mặc định hôm nay")
    nt.add_argument("--workers", type=int, help="số video làm song song, mặc định AFF_WORKERS")
    nt.add_argument("--no-plan", action="store_true", help="bỏ qua plan-day, chỉ làm video đã lên kế hoạch")
    vl = sub.add_parser("videos", help="Liệt kê video của ngày và trạng thái")
    vl.add_argument("--date", help="YYYY-MM-DD, mặc định hôm nay")

    ic = sub.add_parser("import-commissions", help="Nhập báo cáo đơn hàng/hoa hồng (CSV từ Shopee Affiliate), khớp subid, cập nhật điểm sản phẩm")
    ic.add_argument("file", type=Path)
    rp = sub.add_parser("report", help="Báo cáo hoa hồng theo kênh/mẫu/ngành/sản phẩm/video")
    rp.add_argument("--days", type=int, default=30, help="số ngày gần nhất (0 = từ trước tới nay)")
    rp.add_argument("--by", choices=["channel", "template", "hook", "category", "product", "video"], default="channel")
    rp.add_argument("--top", type=int, default=15)
    rp.add_argument("--telegram", action="store_true", help="gửi thêm qua Telegram (cần AFF_TELEGRAM_BOT_TOKEN, AFF_TELEGRAM_CHAT_ID)")

    mp = sub.add_parser("muse-probe", help="Đo %% quota Muse mỗi lần gọi (cần muse-bridge đang chạy trên máy này)")
    mp.add_argument("--kind", choices=list(PROBE_PROMPTS), default="video")
    mp.add_argument("--count", type=int, default=3)
    mp.add_argument("--image", type=Path, help="ảnh sản phẩm làm khung đầu (bắt buộc với --kind video)")
    mu = sub.add_parser("muse-usage", help="Thống kê lượt gọi Muse theo loại")
    mu.add_argument("--days", type=int, default=7)
    dr = sub.add_parser("doctor", help="Kiểm tra máy trước khi chạy: ffmpeg, muse-bridge, ổ đĩa, kênh, sản phẩm, Telegram")
    dr.add_argument("--deep", action="store_true", help="gọi thử Muse (chat + giọng đọc), mất khoảng 1 phút")
    sub.add_parser("serve", help="Chạy API/UI (FastAPI)")
    args = p.parse_args(argv)

    s = get_settings()
    if args.cmd == "init-db":
        _engine()
        print(f"Đã tạo database: {s.db_url}")

    elif args.cmd == "import-products":
        from sqlmodel import Session

        from backend.sourcing.csv_source import CsvProductSource
        from backend.sourcing.scoring import upsert_products

        rows = CsvProductSource(path=args.file).fetch()
        with Session(_engine()) as ses:
            added, updated = upsert_products(ses, rows, s)
        print(f"Đọc {len(rows)} dòng: thêm {added}, cập nhật {updated} sản phẩm.")

    elif args.cmd == "products":
        from sqlmodel import Session, select

        from backend.core.models import Product

        with Session(_engine()) as ses:
            for pr in ses.exec(select(Product).order_by(Product.score.desc()).limit(args.top)):
                print(f"{pr.score:8.2f}  {pr.price_vnd:>9,}đ  {pr.commission_rate:5.1%}  bán {pr.sold:>7,}  {pr.category[:14]:14}  {pr.name[:50]}")

    elif args.cmd == "channel-add":
        from sqlmodel import Session, select

        from backend.core.models import Channel
        from backend.compose.styles import STYLES
        from backend.content.platforms import PLATFORMS, parse_hours
        from backend.links.subid import valid_channel_code

        if not valid_channel_code(args.code):
            sys.exit("Mã kênh phải gồm 2–16 chữ thường hoặc số, không dấu, không khoảng trắng.")
        if args.platform not in PLATFORMS:
            print(f"Lưu ý: nền tảng '{args.platform}' chưa có cấu hình riêng, dùng mặc định. Có sẵn: {', '.join(PLATFORMS)}")
        with Session(_engine()) as ses:
            ch = ses.exec(select(Channel).where(Channel.code == args.code)).first() or Channel(code=args.code, platform=args.platform)
            ch.platform, ch.name, ch.niche, ch.daily_quota, ch.enabled = args.platform, args.name, args.niche, args.quota, not args.disable
            if args.hours is not None:
                ch.post_hours = ",".join(parse_hours(args.hours))
            if args.voice is not None:
                ch.voice_style = args.voice
            if args.started_on:
                ch.started_on = date.fromisoformat(args.started_on)
            if args.style is not None:
                if args.style and args.style not in STYLES:
                    sys.exit(f"Phong cách không có. Chọn: {', '.join(STYLES)}")
                ch.video_style = args.style
            ses.add(ch)
            ses.commit()
        print(f"Đã lưu kênh {args.code} ({args.platform}, {args.quota} bài/ngày, ngách: {args.niche or 'mọi ngành'}).")

    elif args.cmd == "channels":
        from sqlmodel import Session, select

        from backend.core.models import Channel
        from backend.compose.styles import style_for
        from backend.pipeline.runner import channel_hours

        with Session(_engine()) as ses:
            for ch in ses.exec(select(Channel).order_by(Channel.code)):
                hours = ",".join(channel_hours(ch))
                print(f"{ch.code:16} {ch.platform:14} {ch.daily_quota:>3}/ngày  {'bật' if ch.enabled else 'tắt'}  {ch.niche or 'mọi ngành'}  giờ {hours}  hình {style_for(ch.video_style, ch.code).key}  {ch.name}")

    elif args.cmd == "channel-kit":
        from sqlmodel import Session, select

        from backend.channels.kit import make_kit
        from backend.core.models import Channel
        from backend.providers.muse import MuseClient
        from backend.providers.usage import db_recorder

        engine = _engine()
        with Session(engine) as ses:
            ch = ses.exec(select(Channel).where(Channel.code == args.code)).first()
        if ch is None:
            sys.exit(f"Chưa có kênh {args.code}. Thêm bằng: aff channel-add {args.code} tiktok --niche ...")
        client = MuseClient(s.muse_base_url, s.muse_api_key, s.muse_timeout_s, recorder=db_recorder(engine))
        out = s.output_dir / "channels" / ch.code
        kit = make_kit(ch, out, client, None if args.no_images else client)
        print(f"Đã soạn bộ dựng kênh: {out / 'kit.md'}")
        print("Tên gợi ý: " + ", ".join(kit.names[:3]))

    elif args.cmd == "plan-day":
        from sqlmodel import Session

        from backend.links.files import export_daily_links, export_to_convert
        from backend.pipeline.planner import plan_day

        day = _day(args.date)
        out = s.output_dir / f"{day:%Y-%m-%d}"
        with Session(_engine()) as ses:
            plan = plan_day(ses, day, s)
            conv = export_to_convert(ses, day, out)
            daily = export_daily_links(ses, day, out)
        print(f"Ngày {day}: tạo {plan.total} video mới.")
        for code, n in plan.created.items():
            print(f"  {code}: {n}" + (f"  (thiếu {plan.short[code]}: hết sản phẩm phù hợp)" if code in plan.short else ""))
        if conv:
            print(f"Tạo short link cho các subid trong: {conv}\nrồi chạy: aff import-links <file> --date {day}")
        print(f"File link của ngày: {daily}")

    elif args.cmd == "import-links":
        from sqlmodel import Session

        from backend.links.files import export_daily_links, import_short_links
        from backend.pipeline.runner import queue_ready

        day = _day(args.date)
        engine = _engine()
        with Session(engine) as ses:
            n, missing = import_short_links(ses, args.file.read_text(encoding="utf-8-sig"))
            daily = export_daily_links(ses, day, s.output_dir / f"{day:%Y-%m-%d}")
        queued = queue_ready(engine, day, s)
        print(f"Cập nhật {n} short link. File link của ngày: {daily}")
        if queued:
            print(f"Đưa {queued} video đã ghép xong vào hàng chờ duyệt.")
        if missing:
            print(f"Không tìm thấy {len(missing)} subid: {', '.join(missing[:10])}")

    elif args.cmd == "make":
        import logging

        from sqlmodel import Session, select

        from backend.core.models import Video, VideoStatus
        from backend.pipeline.runner import run_day

        logging.basicConfig(level=logging.WARNING, format="%(message)s")
        day = _day(args.date)
        engine = _engine()
        if args.retry_failed:
            with Session(engine) as ses:
                failed = ses.exec(select(Video).where(Video.run_date == day, Video.status == VideoStatus.FAILED)).all()
                for v in failed:
                    v.status = _resume_status(s.output_dir, v)
                    v.attempts = 0
                    ses.add(v)
                ses.commit()
            print(f"Đưa {len(failed)} video failed về làm lại.")

        counts = run_day(engine, day, s, _muse_providers(s, engine), workers=args.workers, limit=args.limit, video_ids=args.video)
        print("Kết quả: " + (", ".join(f"{k} {n}" for k, n in sorted(counts.items())) or "không có video nào cần làm"))
        if counts.get("composed"):
            print("Video 'composed' đang chờ short link: chạy aff import-links rồi aff make lại để đưa vào hàng chờ.")

    elif args.cmd == "night":
        _night(s, _day(args.date), args.workers, plan=not args.no_plan)

    elif args.cmd == "videos":
        from sqlmodel import Session, select

        from backend.core.models import AffiliateLink, Channel, Product, Video

        day = _day(args.date)
        with Session(_engine()) as ses:
            rows = ses.exec(
                select(Video, Channel, Product, AffiliateLink)
                .join(Channel, Channel.id == Video.channel_id)
                .join(Product, Product.id == Video.product_id)
                .join(AffiliateLink, AffiliateLink.video_id == Video.id)
                .where(Video.run_date == day)
                .order_by(Channel.code, Video.id)
            ).all()
            for v, ch, pr, ln in rows:
                err = f"  ! {v.error[:60]}" if v.error else ""
                print(f"v{v.id:<5} {ch.code:10} {v.status:12} {v.template:8} {'link' if ln.short_link else '----'}  {pr.name[:40]}{err}")
        if not rows:
            print(f"Chưa có video nào ngày {day}. Chạy aff plan-day trước.")

    elif args.cmd == "import-commissions":
        from sqlmodel import Session

        from backend.reconcile.importer import import_commissions
        from backend.reconcile.report import apply_feedback

        with Session(_engine()) as ses:
            try:
                res = import_commissions(ses, args.file.read_text(encoding="utf-8-sig"))
            except ValueError as e:
                sys.exit(str(e))
            winners = apply_feedback(ses, s)
        print(f"Đọc {res.rows} dòng: thêm {res.added}, cập nhật {res.updated}; {res.matched} dòng khớp subid của hệ thống.")
        if res.unmatched_subids:
            print(f"Subid không có trong DB ({len(res.unmatched_subids)}): {', '.join(res.unmatched_subids[:10])}")
        print(f"{winners} sản phẩm có đơn; đã cập nhật điểm sản phẩm. Xem: aff report")

    elif args.cmd == "report":
        from sqlmodel import Session

        from backend.reconcile.report import text_report

        since = date.today() - timedelta(days=args.days) if args.days > 0 else None
        with Session(_engine()) as ses:
            text = text_report(ses, since, args.by, args.top)
        print(text)
        if args.telegram:
            if not (s.telegram_bot_token and s.telegram_chat_id):
                sys.exit("Chưa cấu hình AFF_TELEGRAM_BOT_TOKEN và AFF_TELEGRAM_CHAT_ID trong .env.")
            from backend.reconcile.notify import send_telegram

            send_telegram(s.telegram_bot_token, s.telegram_chat_id, text)
            print("Đã gửi Telegram.")

    elif args.cmd == "muse-probe":
        from backend.providers.base import I2VRequest
        from backend.providers.muse import MuseClient
        from backend.providers.usage import db_recorder
        from backend.quota.probe import run_probe

        if args.kind == "video" and not args.image:
            sys.exit("Đo video cần --image <ảnh sản phẩm>.")
        client = MuseClient(s.muse_base_url, s.muse_api_key, s.muse_timeout_s, recorder=db_recorder(_engine()))
        tmp = s.data_dir / "probe"
        prompt = PROBE_PROMPTS[args.kind]
        calls = {
            "chat": lambda i: client.complete([{"role": "user", "content": prompt}], json_mode=True),
            "image": lambda i: client.generate_image(prompt, tmp / f"image_{i}.png"),
            "video": lambda i: client.generate_video(I2VRequest(image=args.image, prompt=prompt), tmp / f"video_{i}.mp4"),
            "speech": lambda i: client.synthesize(prompt, tmp / f"speech_{i}.mp3"),
        }
        res = run_probe(client, args.kind, args.count, calls[args.kind])
        print(f"\nKết quả '{args.kind}': {res.ok_calls} lần thành công, {res.failed_calls} lỗi.")
        if res.seconds:
            print(f"Thời gian trung bình: {sum(res.seconds) / len(res.seconds):.0f} giây/lần")
        if res.deltas:
            print("Quota tăng thêm: " + ", ".join(f"{n} +{d}%" for n, d in res.deltas.items()))
        if res.calls_per_account:
            print(f"Ước tính: {res.percent_per_call:.2f}% mỗi lần → khoảng {res.calls_per_account} lần '{args.kind}' cho 1 tài khoản mỗi kỳ quota.")
        else:
            print("Chưa thấy quota thay đổi: tăng --count hoặc kiểm tra trang Usage của tài khoản.")

    elif args.cmd == "muse-usage":
        from sqlalchemy import func
        from sqlmodel import Session, select

        from backend.core.models import MuseUsage

        since = datetime.now(timezone.utc) - timedelta(days=args.days)
        with Session(_engine()) as ses:
            q = (
                select(MuseUsage.kind, MuseUsage.ok, func.count(), func.avg(MuseUsage.seconds))
                .where(MuseUsage.created_at >= since)
                .group_by(MuseUsage.kind, MuseUsage.ok)
            )
            rows = ses.exec(q).all()
        if not rows:
            print(f"Chưa có lượt gọi Muse nào trong {args.days} ngày.")
        for kind, ok, n, avg in rows:
            print(f"{kind:8} {'ok ' if ok else 'lỗi'} {n:>6} lần  tb {avg or 0:.0f} giây")

    elif args.cmd == "doctor":
        from backend.ops.doctor import format_checks, run_doctor

        checks = run_doctor(_engine(), s, deep=args.deep)
        print(format_checks(checks))
        if any(c.level == "fail" for c in checks):
            sys.exit("Có mục LỖI: sửa trước khi chạy đêm.")
        print("Máy sẵn sàng.")

    elif args.cmd == "serve":
        import uvicorn

        uvicorn.run("backend.app.main:app", host=s.host, port=s.port, reload=False)


if __name__ == "__main__":
    main()
