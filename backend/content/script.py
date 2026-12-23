"""Bước kịch bản: Muse viết hook, lời đọc, caption, hashtag, comment ghim và mô tả cảnh."""

import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from sqlmodel import Session, select

from backend.content.hooks import HookPattern, choose_hook, pick_patterns
from backend.content.platforms import get_platform
from backend.content.templates import BY_KEY, MULTI_TEMPLATES, TEMPLATES, Template
from backend.core.models import Channel, Product, Video, VideoItem
from backend.pipeline.campaign import script_note
from backend.providers.base import LLMProvider

MAX_WORDS = 70  # ~20–25 giây đọc
MULTI_MAX_WORDS = 95  # video nhiều sản phẩm: ~30 giây


@dataclass
class Script:
    hook: str
    lines: list[str]
    caption: str
    hashtags: list[str] = field(default_factory=list)
    comment: str = ""
    scene_prompts: list[str] = field(default_factory=list)
    template: str = ""
    hook_pattern: str = ""  # kiểu hook đã chọn (backend/content/hooks.py)
    hook_scores: list[int] = field(default_factory=list)
    hook_alternatives: list[str] = field(default_factory=list)  # các hook đã viết, theo thứ tự kiểu

    @property
    def voice_text(self) -> str:
        return " ".join([self.hook, *self.lines])

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Script":
        return cls(**json.loads(path.read_text(encoding="utf-8")))


def video_extras(session: Session, video_id: int) -> list[Product]:
    """Sản phẩm thêm của video nhiều sản phẩm, theo thứ tự; [] với video thường."""
    rows = session.exec(
        select(Product).join(VideoItem, VideoItem.product_id == Product.id).where(VideoItem.video_id == video_id).order_by(VideoItem.position)
    ).all()
    return list(rows)


def pick_template(session: Session, video: Video) -> Template:
    """Mẫu ít dùng nhất trong 30 video gần nhất của kênh; hoà thì xoay theo id video."""
    recent = session.exec(
        select(Video.template).where(Video.channel_id == video.channel_id, Video.template != "").order_by(Video.id.desc()).limit(30)
    ).all()
    used = Counter(recent)
    n = len(TEMPLATES)
    order = [TEMPLATES[(video.id + i) % n] for i in range(n)]
    return min(order, key=lambda t: used[t.key])


def _vnd(v: int) -> str:
    return f"{v:,}".replace(",", ".") + "đ" if v else "không rõ"


def _facts(product: Product) -> list[str]:
    facts = [f"Tên sản phẩm: {product.name}", f"Giá hiện tại: {_vnd(product.price_vnd)}", f"Ngành hàng: {product.category or 'không rõ'}"]
    if product.sold:
        facts.append(f"Đã bán: {product.sold:,}".replace(",", "."))
    if product.rating:
        facts.append(f"Đánh giá: {product.rating:.1f}/5")
    return facts


def build_messages(product: Product, channel: Channel, template: Template, n_scenes: int, extras: list[Product] | None = None,
                   hook_patterns: list[HookPattern] | None = None, sale_note: str = "") -> list[dict]:
    """Prompt viết kịch bản. `extras`: sản phẩm thêm của video nhiều sản phẩm (theo thứ tự)."""
    platform = get_platform(channel.platform)
    products = [product, *(extras or [])]
    if len(products) == 1:
        facts = _facts(product)
        what = "cho sản phẩm sau"
        lines_rule = "3–4 câu nói tiếp theo, mỗi câu dưới 15 từ"
        max_words = MAX_WORDS
    else:
        facts = [f"Món {k}: " + "; ".join(_facts(p)) for k, p in enumerate(products, 1)]
        what = f"giới thiệu {len(products)} sản phẩm sau, đúng thứ tự"
        lines_rule = f"{len(products) + 1} câu: mỗi món đúng 1 câu theo thứ tự (dưới 18 từ), thêm 1 câu chốt"
        max_words = MULTI_MAX_WORDS
    guide = template.guide.replace("{n}", str(len(products)))
    if hook_patterns:
        kinds = "; ".join(f"{i}) {p.name}: {p.guide}" for i, p in enumerate(hook_patterns, 1))
        hook_rule = (f'- "hooks": đúng {len(hook_patterns)} câu mở đầu khác nhau, mỗi câu dưới 12 từ, nói hoặc gợi đúng sản phẩm, '
                     f"lần lượt theo các kiểu: {kinds}.")
        hook_json = '"hooks": ["..."], '
    else:
        hook_rule = '- "hook": 1 câu mở đầu dưới 12 từ, gây tò mò ngay giây đầu.'
        hook_json = '"hook": "...", '

    system = (
        "Bạn là người làm video ngắn bán hàng Shopee (TikTok/Reels/Shopee Video) bằng tiếng Việt, giọng nói tự nhiên như người thật review. "
        "Chỉ dùng thông tin được cho; KHÔNG bịa thông số, công dụng y tế, khuyến mãi hay quà tặng không có trong dữ liệu."
    )
    user = f"""Viết kịch bản video dọc 15–30 giây {what}.

{chr(10).join([*facts, *([sale_note] if sale_note else [])])}
Kênh: {channel.name or channel.code} (ngách: {channel.niche or 'tổng hợp'}), đăng trên {platform.name}
Mẫu kịch bản: {template.name}: {guide}

Yêu cầu:
{hook_rule}
- "lines": {lines_rule}, tổng cả hook và lines dưới {max_words} từ; câu cuối nói ý "{platform.cta}".
- "caption": caption đăng bài cho {platform.name}: {platform.style}; dưới {platform.caption_max} ký tự.
- "hashtags": 4–6 hashtag tiếng Việt không dấu, có "#shopee".
- "comment": nội dung bình luận ngắn mời bấm link (link sẽ được chèn sau, không tự viết link).
- "scene_prompts": đúng {n_scenes} mô tả chuyển động máy quay cho clip làm từ ảnh sản phẩm thật (tiếng Anh), sản phẩm phải giữ nguyên hình dạng, màu, chữ; chỉ chuyển động máy nhẹ, ánh sáng, bối cảnh.

Trả về đúng một JSON: {{{hook_json}"lines": ["..."], "caption": "...", "hashtags": ["..."], "comment": "...", "scene_prompts": ["..."]}}"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _clean_list(v, limit: int) -> list[str]:
    if isinstance(v, str):
        v = [v]
    return [str(x).strip() for x in (v or []) if str(x).strip()][:limit]


def parse_script(raw: str | dict, template_key: str, n_scenes: int, max_words: int = MAX_WORDS) -> Script:
    data = json.loads(raw) if isinstance(raw, str) else raw
    hooks = _clean_list(data.get("hooks"), 5)
    hook = hooks[0] if hooks else str(data.get("hook", "")).strip()
    lines = _clean_list(data.get("lines"), 6)
    if not hook or not lines:
        raise ValueError("Kịch bản thiếu hook hoặc lines")
    # cắt bớt nếu quá dài để video không vượt ~25 giây
    words = len(hook.split())
    kept = []
    for line in lines:
        words += len(line.split())
        if words > max_words and kept:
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
        hook_alternatives=hooks,
    )


def write_script(session: Session, llm: LLMProvider, video: Video, workdir: Path, n_scenes: int, hook_variants: int = 3,
                 sale_lead_days: int = 0) -> Script:
    product = session.get(Product, video.product_id)
    channel = session.get(Channel, video.channel_id)
    extras = video_extras(session, video.id)
    if extras:
        template = BY_KEY.get(video.template) or MULTI_TEMPLATES[1 if len(extras) == 1 else 0]
    else:
        template = BY_KEY.get(video.template) or pick_template(session, video)
    patterns = pick_patterns(video.id, hook_variants) if hook_variants > 1 else []
    raw = llm.complete(build_messages(product, channel, template, n_scenes, extras, patterns, script_note(video.run_date, sale_lead_days)), json_mode=True)
    script = parse_script(raw, template.key, n_scenes, MULTI_MAX_WORDS if extras else MAX_WORDS)
    if len(script.hook_alternatives) > 1:
        best, scores = choose_hook(llm, script.hook_alternatives, product.name)
        script.hook, script.hook_scores = script.hook_alternatives[best], scores
        if best < len(patterns):
            script.hook_pattern = patterns[best].key
    video.hook_pattern = script.hook_pattern
    workdir.mkdir(parents=True, exist_ok=True)
    script.save(workdir / "script.json")
    video.template = template.key
    return script
