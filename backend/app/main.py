"""FastAPI: UI duyệt/đăng (`/`), báo cáo (`/report`), vận hành (`/ops`) và API cho UI.

Chạy bằng `aff serve`, mở http://127.0.0.1:8100 trên máy chạy hệ thống.
"""

from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from sqlmodel import Session, select

from backend.app.ops import build_router
from backend.core.config import get_settings
from backend.core.db import init_db, make_engine
from backend.core.models import AffiliateLink, Channel, Product, Video
from backend.links.files import export_daily_links, export_to_convert, import_short_links
from backend.pipeline.runner import queue_ready
from backend.reconcile.importer import import_commissions
from backend.reconcile.report import GROUPS, apply_feedback, breakdown, totals
from backend.review import service
from backend.review.service import REJECT_REASONS, ReviewError

engine = make_engine()
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db(engine)
    yield


app = FastAPI(title="future — affiliate Shopee", lifespan=lifespan)
app.include_router(build_router(engine))


@app.middleware("http")
async def same_origin_only(request: Request, call_next):
    """UI không có đăng nhập: chặn trang web khác (mở cùng trình duyệt) gửi lệnh tới máy này."""
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD") and origin and urlsplit(origin).netloc != request.headers.get("host"):
        return JSONResponse({"detail": "Yêu cầu từ trang web khác bị chặn."}, status_code=403)
    return await call_next(request)


def _do(fn):
    """Chạy một thao tác duyệt; lỗi nghiệp vụ trả 400 với thông báo tiếng Việt."""
    try:
        with Session(engine) as s:
            return fn(s)
    except ReviewError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/", response_class=HTMLResponse)
def review_page() -> str:
    return (STATIC / "review.html").read_text(encoding="utf-8")


@app.get("/report", response_class=HTMLResponse)
def report_page() -> str:
    return (STATIC / "report.html").read_text(encoding="utf-8")


@app.get("/ops", response_class=HTMLResponse)
def ops_page() -> str:
    return (STATIC / "ops.html").read_text(encoding="utf-8")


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


# ---- API cho UI duyệt/đăng ----

@app.get("/api/review/{run_date}")
def review_day(run_date: date, channel: str | None = None) -> dict:
    with Session(engine) as s:
        return {
            "date": run_date.isoformat(),
            "reasons": REJECT_REASONS,
            "summary": service.day_summary(s, run_date),
            "videos": service.list_day(s, get_settings(), run_date, channel or None),
        }


@app.post("/api/videos/{video_id}/approve")
def approve(video_id: int) -> dict:
    return {"status": str(_do(lambda s: service.approve(s, video_id)).status)}


@app.post("/api/videos/{video_id}/reject")
def reject(video_id: int, reason: str = Body(embed=True)) -> dict:
    return {"status": str(_do(lambda s: service.reject(s, video_id, reason)).status)}


@app.post("/api/videos/{video_id}/posted")
def posted(video_id: int, url: str = Body(embed=True), ai_labeled: bool = Body(False, embed=True)) -> dict:
    return {"status": "posted", "url": _do(lambda s: service.mark_posted(s, video_id, url, ai_labeled)).url}


@app.post("/api/videos/{video_id}/pinned")
def pinned(video_id: int, pinned: bool = Body(True, embed=True)) -> dict:
    return {"comment_pinned": _do(lambda s: service.set_comment_pinned(s, video_id, pinned)).comment_pinned}


@app.get("/api/videos/{video_id}/file/{name}")
def video_file(video_id: int, name: str, download: bool = False) -> FileResponse:
    path = _do(lambda s: service.media_file(s, get_settings(), video_id, name))
    filename = f"v{video_id}_{name}" if download else None
    return FileResponse(path, filename=filename, content_disposition_type="attachment" if download else "inline")


@app.get("/api/days/{run_date}/links-to-convert")
def links_to_convert(run_date: date) -> FileResponse:
    """CSV các subid còn thiếu short link, để tạo link trên trang Shopee Affiliate."""
    with Session(engine) as s:
        path = export_to_convert(s, run_date, get_settings().output_dir / f"{run_date:%Y-%m-%d}")
    if path is None:
        raise HTTPException(404, "Mọi video của ngày đã có short link.")
    return FileResponse(path, filename=path.name)


@app.post("/api/days/{run_date}/links")
def upload_links(run_date: date, csv: str = Body(embed=True)) -> dict:
    """Nhập CSV short link (cột subid + short link), rồi đưa video đã ghép xong vào hàng chờ."""
    settings = get_settings()
    with Session(engine) as s:
        try:
            n, missing = import_short_links(s, csv)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        export_daily_links(s, run_date, settings.output_dir / f"{run_date:%Y-%m-%d}")
    return {"updated": n, "missing": missing, "queued": queue_ready(engine, run_date, settings)}


# ---- Đối soát hoa hồng ----

@app.get("/api/report")
def report(days: int = 30, by: str = "channel") -> dict:
    if by not in GROUPS:
        raise HTTPException(400, f"by phải là một trong: {', '.join(GROUPS)}")
    since = date.today() - timedelta(days=days) if days > 0 else None
    with Session(engine) as s:
        return {"since": since.isoformat() if since else None, "by": by, "totals": totals(s, since, get_settings().tax_rate), "rows": breakdown(s, by, since)}


@app.post("/api/commissions")
def upload_commissions(csv: str = Body(embed=True)) -> dict:
    """Nhập CSV báo cáo đơn hàng/hoa hồng, khớp subid, cập nhật điểm sản phẩm."""
    with Session(engine) as s:
        try:
            res = import_commissions(s, csv)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        winners = apply_feedback(s, get_settings())
    return {"rows": res.rows, "added": res.added, "updated": res.updated, "matched": res.matched,
            "unmatched_subids": res.unmatched_subids, "products_with_orders": winners}
