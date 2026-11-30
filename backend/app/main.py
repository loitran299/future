"""FastAPI: hiện mới có API đọc dữ liệu; UI duyệt/đăng làm ở tuần 3."""

from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI
from sqlmodel import Session, select

from backend.core.db import init_db, make_engine
from backend.core.models import AffiliateLink, Channel, Product, Video

engine = make_engine()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db(engine)
    yield


app = FastAPI(title="future — affiliate Shopee", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/products")
def products(limit: int = 50) -> list[Product]:
    with Session(engine) as s:
        return list(s.exec(select(Product).order_by(Product.score.desc()).limit(limit)))


@app.get("/channels")
def channels() -> list[Channel]:
    with Session(engine) as s:
        return list(s.exec(select(Channel).order_by(Channel.code)))


@app.get("/days/{run_date}/videos")
def day_videos(run_date: date) -> list[dict]:
    with Session(engine) as s:
        rows = s.exec(
            select(Video, AffiliateLink, Product, Channel)
            .join(AffiliateLink, AffiliateLink.video_id == Video.id)
            .join(Product, Product.id == Video.product_id)
            .join(Channel, Channel.id == Video.channel_id)
            .where(Video.run_date == run_date)
        ).all()
        return [
            {"video_id": v.id, "status": v.status, "channel": c.code, "subid": l.subid, "short_link": l.short_link, "product": p.name}
            for v, l, p, c in rows
        ]
