"""Bước kịch bản: Muse viết hook, lời đọc, caption, hashtag, comment ghim và mô tả cảnh."""

import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from sqlmodel import Session, select

from backend.content.platforms import get_platform
from backend.content.templates import BY_KEY, TEMPLATES, Template
from backend.core.models import Channel, Product, Video
from backend.providers.base import LLMProvider

MAX_WORDS = 70  # ~20–25 giây đọc


@dataclass
class Script:
    hook: str
    lines: list[str]
    caption: str
    hashtags: list[str] = field(default_factory=list)
    comment: str = ""
    scene_prompts: list[str] = field(default_factory=list)
    template: str = ""

    @property
    def voice_text(self) -> str:
        return " ".join([self.hook, *self.lines])

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Script":
        return cls(**json.loads(path.read_text(encoding="utf-8")))


def pick_template(session: Session, video: Video) -> Template:
    """Mẫu ít dùng nhất trong 30 video gần nhất của kênh; hoà thì xoay theo id video."""
    recent = session.exec(
        select(Video.template).where(Video.channel_id == video.channel_id, Video.template != "").order_by(Video.id.desc()).limit(30)
    ).all()
    used = Counter(recent)
    n = len(TEMPLATES)
    order = [TEMPLATES[(video.id + i) % n] for i in range(n)]
    return min(order, key=lambda t: used[t.key])


def build_messages(product: Product, channel: Channel, template: Template, n_scenes: int) -> list[dict]:
    price = f"{product.price_vnd:,}".replace(",", ".") + "đ" if product.price_vnd else "không rõ"
    facts = [
        f"Tên sản phẩm: {product.name}",
        f"Giá hiện tại: {price}",
        f"Ngành hàng: {product.category or 'không rõ'}",
    ]
    platform = get_platform(channel.platform)
    if product.sold:
        facts.append(f"Đã bán: {product.sold:,}".replace(",", "."))
    if product.rating:
        facts.append(f"Đánh giá: {product.rating:.1f}/5")
    system = (
        "Bạn là người làm video ngắn bán hàng Shopee (TikTok/Reels/Shopee Video) bằng tiếng Việt, giọng nói tự nhiên như người thật review. "
        "Chỉ dùng thông tin được cho; KHÔNG bịa thông số, công dụng y tế, khuyến mãi hay quà tặng không có trong dữ liệu."
    )
    user = f"""Viết kịch bản video dọc 15–25 giây cho sản phẩm sau.

{chr(10).join(facts)}
Kênh: {channel.name or channel.code} (ngách: {channel.niche or 'tổng hợp'}), đăng trên {platform.name}
Mẫu kịch bản: {template.name}: {template.guide}

Yêu cầu:
- "hook": 1 câu mở đầu dưới 12 từ, gây tò mò ngay giây đầu.
- "lines": 3–4 câu nói tiếp theo, mỗi câu dưới 15 từ, tổng cả hook và lines dưới {MAX_WORDS} từ; câu cuối nói ý "{platform.cta}".
- "caption": caption đăng bài cho {platform.name}: {platform.style}; dưới {platform.caption_max} ký tự.
- "hashtags": 4–6 hashtag tiếng Việt không dấu, có "#shopee".
- "comment": nội dung bình luận ngắn mời bấm link (link sẽ được chèn sau, không tự viết link).
- "scene_prompts": đúng {n_scenes} mô tả chuyển động máy quay cho clip làm từ ảnh sản phẩm thật (tiếng Anh), sản phẩm phải giữ nguyên hình dạng, màu, chữ; chỉ chuyển động máy nhẹ, ánh sáng, bối cảnh.

Trả về đúng một JSON: {{"hook": "...", "lines": ["..."], "caption": "...", "hashtags": ["..."], "comment": "...", "scene_prompts": ["..."]}}"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _clean_list(v, limit: int) -> list[str]:
    if isinstance(v, str):
        v = [v]
    return [str(x).strip() for x in (v or []) if str(x).strip()][:limit]


def parse_script(raw: str | dict, template_key: str, n_scenes: int) -> Script:
    data = json.loads(raw) if isinstance(raw, str) else raw
    hook = str(data.get("hook", "")).strip()
    lines = _clean_list(data.get("lines"), 5)
    if not hook or not lines:
        raise ValueError("Kịch bản thiếu hook hoặc lines")
    # cắt bớt nếu quá dài để video không vượt ~25 giây
    words = len(hook.split())
    kept = []
    for line in lines:
        words += len(line.split())
        if words > MAX_WORDS and kept:
            break
        kept.append(line)
    tags = ["#" + t.lstrip("#").replace(" ", "") for t in _clean_list(data.get("hashtags"), 8)]
    if "#shopee" not in [t.lower() for t in tags]:
        tags.append("#shopee")
    scenes = _clean_list(data.get("scene_prompts"), n_scenes)
    while len(scenes) < n_scenes:
        scenes.append("slow cinematic push-in on the product, soft studio light, product unchanged")
    return Script(
        hook=hook,
        lines=kept,
        caption=str(data.get("caption", "")).strip() or hook,
        hashtags=tags,
        comment=str(data.get("comment", "")).strip() or "Link sản phẩm ở đây nè 👇",
        scene_prompts=scenes,
        template=template_key,
    )


def write_script(session: Session, llm: LLMProvider, video: Video, workdir: Path, n_scenes: int) -> Script:
    product = session.get(Product, video.product_id)
    channel = session.get(Channel, video.channel_id)
    template = BY_KEY.get(video.template) or pick_template(session, video)
    raw = llm.complete(build_messages(product, channel, template, n_scenes), json_mode=True)
    script = parse_script(raw, template.key, n_scenes)
    workdir.mkdir(parents=True, exist_ok=True)
    script.save(workdir / "script.json")
    video.template = template.key
    return script
