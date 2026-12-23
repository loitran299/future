"""`aff doctor`: kiểm tra máy trước khi chạy đêm (ffmpeg, muse-bridge, ổ đĩa, DB, kênh, sản phẩm).

Mỗi mục trả `ok` / `warn` / `fail`; có `fail` thì không nên chạy đêm.
"""

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import httpx
from sqlalchemy.engine import Engine
from sqlmodel import Session, func, select

from backend.core.config import Settings
from backend.core.models import Channel, Product
from backend.media import ffmpeg


@dataclass
class Check:
    name: str
    level: str  # ok | warn | fail
    detail: str


def _tool(path: str) -> str | None:
    return shutil.which(path) or (path if Path(path).is_file() else None)


def check_ffmpeg() -> list[Check]:
    out = []
    for name, path in (("ffmpeg", ffmpeg.FFMPEG), ("ffprobe", ffmpeg.FFPROBE)):
        found = _tool(path)
        out.append(Check(name, "ok" if found else "fail", found or f"không thấy '{path}' (cài ffmpeg, thêm vào PATH hoặc đặt FFMPEG_PATH/FFPROBE_PATH)"))
    if _tool(ffmpeg.FFMPEG):
        r = subprocess.run([ffmpeg.FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        has_ass = any(line.split()[1:2] == ["ass"] for line in r.stdout.splitlines() if line.strip())
        out.append(Check("ffmpeg có libass (phụ đề)", "ok" if has_ass else "fail", "có" if has_ass else "bản ffmpeg này không có filter 'ass'; tải bản full"))
    return out


def check_disk(settings: Settings, min_gb: float = 5.0) -> Check:
    target = settings.output_dir if settings.output_dir.exists() else Path(".")
    free = shutil.disk_usage(target.resolve()).free / 1e9
    level = "fail" if free < 1 else "warn" if free < min_gb else "ok"
    return Check("ổ đĩa", level, f"còn {free:.1f} GB ở {target.resolve()}")


def check_db(engine: Engine, settings: Settings) -> list[Check]:
    with Session(engine) as s:
        channels = s.exec(select(Channel).where(Channel.enabled == True)).all()  # noqa: E712
        products = s.exec(select(func.count()).select_from(Product).where(Product.score > 0)).one()
    need = sum(c.daily_quota for c in channels)
    out = [Check("kênh đang bật", "ok" if channels else "fail",
                 f"{len(channels)} kênh, tối đa {need} video/ngày" if channels else "chưa có kênh: aff channel-add ...")]
    level = "fail" if products == 0 else "warn" if products < need * 3 else "ok"
    out.append(Check("sản phẩm dùng được", level, f"{products} sản phẩm có điểm > 0"
                     + (" (nên có ≥ 3 lần số video/ngày để không hết hàng sau vài ngày)" if level == "warn" else "")))
    return out


def check_muse(settings: Settings, deep: bool = False, transport: httpx.BaseTransport | None = None) -> list[Check]:
    headers = {"Authorization": f"Bearer {settings.muse_api_key}"} if settings.muse_api_key else {}
    try:
        with httpx.Client(base_url=settings.muse_base_url.rstrip("/"), headers=headers, timeout=10, transport=transport) as c:
            r = c.get("/v1/models")
            r.raise_for_status()
            n = len(r.json().get("data", []))
    except (httpx.HTTPError, ValueError) as e:
        return [Check("muse-bridge", "fail", f"không gọi được {settings.muse_base_url}/v1/models: {e}")]
    out = [Check("muse-bridge", "ok", f"{settings.muse_base_url} trả {n} model")]
    if deep:
        from backend.providers.muse import MuseClient

        client = MuseClient(settings.muse_base_url, settings.muse_api_key, 180, transport=transport)
        try:
            client.complete([{"role": "user", "content": 'Trả JSON {"ok": true}'}], json_mode=True)
            out.append(Check("muse chat", "ok", "trả lời được"))
        except Exception as e:  # noqa: BLE001
            out.append(Check("muse chat", "fail", str(e)[:200]))
        try:
            with tempfile.TemporaryDirectory() as tmp:
                client.synthesize("Xin chào, đây là thử giọng.", Path(tmp) / "t.mp3")
            out.append(Check("muse giọng đọc", "ok", "tạo được file giọng"))
        except Exception as e:  # noqa: BLE001
            out.append(Check("muse giọng đọc", "fail", str(e)[:200]))
    return out


def check_misc(settings: Settings) -> list[Check]:
    out = []
    if settings.music_dir is not None:
        n = len(list(settings.music_dir.rglob("*.mp3"))) if settings.music_dir.is_dir() else 0
        out.append(Check("nhạc nền", "ok" if n else "warn", f"{n} file mp3 ở {settings.music_dir}"))
    tg = bool(settings.telegram_bot_token and settings.telegram_chat_id)
    out.append(Check("Telegram", "ok" if tg else "warn", "đã cấu hình" if tg else "chưa cấu hình: chạy đêm lỗi sẽ không có tin báo"))
    api = settings.shopee_ready
    out.append(Check("Shopee Open API", "ok" if api else "warn", "đã có AppID/Secret" if api else "chưa cấu hình: nhập sản phẩm, short link, hoa hồng bằng CSV"))
    return out


def run_doctor(engine: Engine, settings: Settings, deep: bool = False, muse_transport: httpx.BaseTransport | None = None) -> list[Check]:
    return [*check_ffmpeg(), check_disk(settings), *check_db(engine, settings),
            *check_muse(settings, deep, muse_transport), *check_misc(settings)]


def format_checks(checks: list[Check]) -> str:
    mark = {"ok": "OK  ", "warn": "CHÚ Ý", "fail": "LỖI "}
    return "\n".join(f"[{mark[c.level]}] {c.name}: {c.detail}" for c in checks)
