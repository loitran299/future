"""API của trang Vận hành (`/ops`): kênh, sản phẩm, chạy việc nền, kiểm tra máy."""

from datetime import date, timedelta

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, func, select

from backend.app.jobs import JobBusy, JobRunner
from backend.channels.service import VIOLATION_KINDS, ChannelError, add_violation, resume_channel, save_channel
from backend.compose.styles import STYLES
from backend.content.platforms import PLATFORMS, get_platform
from backend.core.config import get_settings
from backend.core.models import Channel, Product, Violation
from backend.pipeline import night
from backend.pipeline.campaign import next_sale
from backend.pipeline.planner import effective_quota
from backend.pipeline.runner import queue_ready, run_day
from backend.review.service import day_summary
from backend.shopee.client import make_client
from backend.sourcing.csv_source import CsvProductSource
from backend.sourcing.scoring import upsert_products


class ChannelIn(BaseModel):
    code: str
    platform: str
    name: str = ""
    niche: str = ""
    keywords: str = ""
    daily_quota: int = 2
    post_hours: str = ""
    video_style: str = ""
    voice_style: str = ""
    started_on: date | None = None
    enabled: bool = True


class ViolationIn(BaseModel):
    kind: str
    note: str = ""
    pause_days: int = 0


JOBS = {"night": "Chạy trọn một ngày", "make": "Làm tiếp video dở", "retry": "Làm lại video lỗi", "plan": "Chỉ lên kế hoạch",
        "hunt": "Săn sản phẩm", "links": "Tạo short link", "commissions": "Kéo hoa hồng"}
NEEDS_API = {"hunt", "links", "commissions"}


def build_router(engine) -> APIRouter:
    r = APIRouter(prefix="/api/ops")
    jobs = JobRunner()

    def channel_do(fn) -> dict:
        try:
            with Session(engine) as s:
                return {"code": fn(s).code}
        except ChannelError as e:
            raise HTTPException(400, str(e)) from e

    @r.get("")
    def overview(day: date | None = None) -> dict:
        s = get_settings()
        today = date.today()
        day = day or today
        sale = next_sale(today)
        with Session(engine) as ses:
            channels = ses.exec(select(Channel).order_by(Channel.code)).all()
            usable = ses.exec(select(func.count()).select_from(Product).where(Product.score > 0)).one()
            top = ses.exec(select(Product).where(Product.score > 0).order_by(Product.score.desc()).limit(20)).all()
            log = ses.exec(select(Violation, Channel.code).join(Channel, Channel.id == Violation.channel_id)
                           .order_by(Violation.happened_on.desc(), Violation.id.desc()).limit(20)).all()
            return {
                "day": day.isoformat(),
                "summary": day_summary(ses, day),
                "shopee_api": s.shopee_ready,
                "telegram": bool(s.telegram_bot_token and s.telegram_chat_id),
                "sale": {"name": sale.name, "day": sale.day.isoformat(), "days_left": (sale.day - today).days},
                "products": {"usable": usable, "top": [
                    {"name": p.name, "url": p.url, "price_vnd": p.price_vnd, "commission_rate": p.commission_rate, "sold": p.sold,
                     "category": p.category, "orders": p.orders, "last_used_on": p.last_used_on} for p in top]},
                "channels": [{**c.model_dump(exclude={"id", "created_at"}), "platform_name": get_platform(c.platform).name,
                              "quota_day": effective_quota(c, day, s) if c.enabled else 0} for c in channels],
                "violations": [{"channel": code, "happened_on": v.happened_on, "kind": v.kind, "note": v.note} for v, code in log],
                "options": {"platforms": {k: p.name for k, p in PLATFORMS.items()}, "styles": {k: st.name for k, st in STYLES.items()},
                            "violation_kinds": VIOLATION_KINDS, "jobs": {k: v for k, v in JOBS.items() if s.shopee_ready or k not in NEEDS_API}},
            }

    @r.get("/doctor")
    def doctor() -> list[dict]:
        from backend.ops.doctor import run_doctor

        return [{"name": c.name, "level": c.level, "detail": c.detail} for c in run_doctor(engine, get_settings())]

    @r.post("/channels")
    def channel_save(ch: ChannelIn) -> dict:
        fields = ch.model_dump(exclude={"code"})
        return channel_do(lambda s: save_channel(s, ch.code, **fields))

    @r.post("/channels/{code}/violations")
    def violation(code: str, v: ViolationIn) -> dict:
        return channel_do(lambda s: add_violation(s, get_settings(), code, v.kind, v.note, v.pause_days))

    @r.post("/channels/{code}/resume")
    def resume(code: str) -> dict:
        return channel_do(lambda s: resume_channel(s, code))

    @r.post("/products")
    def products(csv: str = Body(embed=True)) -> dict:
        try:
            rows = CsvProductSource(text=csv.lstrip("\ufeff")).fetch()
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        with Session(engine) as s:
            added, updated = upsert_products(s, rows, get_settings())
        return {"rows": len(rows), "added": added, "updated": updated}

    @r.get("/job")
    def job() -> dict:
        return jobs.snapshot()

    @r.post("/job/stop")
    def job_stop() -> dict:
        jobs.stop()
        return jobs.snapshot()

    @r.post("/job/{name}")
    def job_start(name: str, day: date = Body(embed=True)) -> dict:
        s = get_settings()
        if name not in JOBS:
            raise HTTPException(404, "Không có việc này.")
        if abs(day - date.today()) > timedelta(days=60):
            raise HTTPException(400, "Ngày quá xa hôm nay, kiểm tra lại ô ngày.")
        client = make_client(s)
        if name in NEEDS_API and client is None:
            raise HTTPException(400, "Cần AFF_SHOPEE_APP_ID và AFF_SHOPEE_SECRET trong file .env.")

        def work(say, should_stop) -> None:
            if name == "night":
                night.run_night(engine, s, day, say=say, should_stop=should_stop)
            elif name == "plan":
                night.plan(engine, s, day, say, client)
            elif name in ("make", "retry"):
                if name == "retry":
                    say(f"Đưa {night.reset_failed(engine, s, day)} video lỗi về làm lại.")
                counts = run_day(engine, day, s, night.muse_providers(s, engine), log_fn=say, should_stop=should_stop)
                say("Kết quả: " + (", ".join(f"{k} {n}" for k, n in sorted(counts.items())) or "không có video nào cần làm"))
            else:
                with Session(engine) as ses:
                    if name == "hunt":
                        night.hunt(ses, s, say, client)
                    elif name == "commissions":
                        night.sync(ses, s, say, client)
                    else:
                        night.make_links(ses, day, say, client)
                if name == "links":
                    say(f"Đưa {queue_ready(engine, day, s)} video đã ghép vào hàng chờ duyệt.")

        try:
            jobs.start(JOBS[name], work)
        except JobBusy as e:
            raise HTTPException(409, str(e)) from e
        return jobs.snapshot()

    return r
