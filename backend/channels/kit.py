"""Bộ dựng kênh mới: Muse gợi ý tên, bio, ý tưởng video giới thiệu; tạo ảnh đại diện và ảnh bìa;
kèm kế hoạch nuôi kênh 14 ngày theo nền tảng.

Máy chỉ soạn sẵn; người tự tạo tài khoản và điền thông tin (content-rules: không tự động hoá
tạo/đăng tài khoản). Kết quả ở `output/channels/<mã kênh>/`.
"""

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path

from backend.content.platforms import get_platform
from backend.core.models import Channel
from backend.providers.base import ImageProvider, LLMProvider

log = logging.getLogger(__name__)

BIO_MAX = {"tiktok": 80, "facebook": 255, "instagram": 150, "youtube": 1000, "threads": 150, "shopee_video": 120}

WARMUP: dict[str, list[str]] = {
    "tiktok": [
        "Ngày 1: tạo tài khoản bằng số điện thoại/email riêng của kênh, điền tên, ảnh đại diện, bio. Chưa đăng gì.",
        "Ngày 1–3: lướt For You 20–30 phút/ngày đúng ngách, thả tim, theo dõi vài kênh cùng ngách. Không bình luận quảng cáo.",
        "Ngày 3: đăng video giới thiệu kênh (không link, không bán).",
        "Ngày 4–14: mỗi ngày đúng 1 video (máy tự giới hạn), bật nhãn 'Nội dung do AI tạo', không watermark nền tảng khác.",
        "Khi đủ 1.000 follower: chuyển tài khoản doanh nghiệp, đặt link Shopee ở bio. Trước đó không để link.",
        "Không đăng lại cùng một file video ở kênh khác; không dùng nhiều tài khoản để đẩy nhau.",
    ],
    "facebook": [
        "Ngày 1: tạo Trang (Page) từ tài khoản cá nhân thật, chọn danh mục 'Mua sắm & bán lẻ' hoặc 'Người sáng tạo nội dung', điền tên, ảnh, ảnh bìa, giới thiệu.",
        "Ngày 1–3: mời bạn bè thật thích Trang; đăng 1 bài giới thiệu Trang (ảnh bìa + bio).",
        "Ngày 3–14: mỗi ngày 1 Reels (máy tự giới hạn), link Shopee để ở bình luận đầu rồi ghim, không để link trong caption.",
        "Chọn nhãn 'Thông tin AI' khi Facebook hỏi; caption có #quangcao.",
        "Không chia sẻ cùng một video sang nhiều Trang; mỗi Trang nhận biến thể riêng.",
    ],
}
WARMUP_DEFAULT = [
    "Ngày 1: tạo tài khoản, điền tên, ảnh đại diện, bio; chưa đăng.",
    "Ngày 3: đăng video giới thiệu kênh.",
    "Ngày 4–14: mỗi ngày 1 video, gắn nhãn AI theo nền tảng, chưa đặt nhiều link.",
]


@dataclass
class ChannelKit:
    names: list[str] = field(default_factory=list)
    handles: list[str] = field(default_factory=list)
    bio: str = ""
    page_about: str = ""  # đoạn giới thiệu dài (Facebook/YouTube)
    intro_ideas: list[str] = field(default_factory=list)  # ý tưởng video giới thiệu / video đầu
    avatar_prompt: str = ""
    cover_prompt: str = ""
    avatar: str = ""
    cover: str = ""
    warmup: list[str] = field(default_factory=list)


def build_kit_messages(channel: Channel) -> list[dict]:
    pf = get_platform(channel.platform)
    bio_max = BIO_MAX.get(pf.key, 150)
    system = ("Bạn đặt tên và xây dựng hình ảnh cho kênh video ngắn review đồ dùng Shopee tại Việt Nam. "
              "Không mạo danh thương hiệu hay người nổi tiếng, không dùng tên thương hiệu có thật, không hứa hẹn sai sự thật.")
    user = f"""Kênh mới trên {pf.name}, ngách: {channel.niche or 'đồ dùng tổng hợp giá tốt'}, giọng đọc: {channel.voice_style or 'thân thiện'}.

Trả về đúng một JSON:
{{"names": ["5 tên kênh tiếng Việt ngắn, dễ nhớ"], "handles": ["5 tên người dùng không dấu, chữ thường, số và dấu chấm/gạch dưới"],
"bio": "bio dưới {bio_max} ký tự, nói kênh review gì, có 1 emoji, ghi rõ có dùng link tiếp thị liên kết",
"page_about": "đoạn giới thiệu 2–3 câu cho trang/kênh",
"intro_ideas": ["3 ý tưởng video giới thiệu/đầu tiên, mỗi ý 1 câu"],
"avatar_prompt": "mô tả ảnh đại diện bằng tiếng Anh: biểu tượng đơn giản, phẳng, màu nổi, không chữ, không người thật",
"cover_prompt": "mô tả ảnh bìa ngang bằng tiếng Anh theo ngách, không chữ, không logo thương hiệu"}}"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _list(v, n: int) -> list[str]:
    if isinstance(v, str):
        v = [v]
    return [str(x).strip() for x in (v or []) if str(x).strip()][:n]


def make_kit(channel: Channel, out_dir: Path, llm: LLMProvider, image: ImageProvider | None = None) -> ChannelKit:
    """Soạn bộ dựng kênh vào `out_dir` (kit.json, kit.md, avatar.png, cover.png). Ảnh lỗi thì bỏ qua."""
    out_dir.mkdir(parents=True, exist_ok=True)
    data = json.loads(llm.complete(build_kit_messages(channel), json_mode=True))
    pf = get_platform(channel.platform)
    kit = ChannelKit(
        names=_list(data.get("names"), 5),
        handles=[h.lower().replace(" ", "") for h in _list(data.get("handles"), 5)],
        bio=str(data.get("bio", "")).strip()[: BIO_MAX.get(pf.key, 150)],
        page_about=str(data.get("page_about", "")).strip(),
        intro_ideas=_list(data.get("intro_ideas"), 3),
        avatar_prompt=str(data.get("avatar_prompt", "")).strip(),
        cover_prompt=str(data.get("cover_prompt", "")).strip(),
        warmup=WARMUP.get(pf.key, WARMUP_DEFAULT),
    )
    if not kit.names or not kit.bio:
        raise ValueError("Muse trả thiếu tên kênh hoặc bio")
    if image is not None:
        for attr, prompt, size in (("avatar", kit.avatar_prompt, "1024x1024"), ("cover", kit.cover_prompt, "1792x1024")):
            if not prompt:
                continue
            try:
                image.generate_image(prompt, out_dir / f"{attr}.png", size=size)
                setattr(kit, attr, f"{attr}.png")
            except Exception as e:  # noqa: BLE001 - thiếu ảnh không làm hỏng bộ dựng kênh
                log.warning("Không tạo được %s: %s", attr, e)
    (out_dir / "kit.json").write_text(json.dumps(asdict(kit), ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "kit.md").write_text(render_md(channel, kit), encoding="utf-8")
    return kit


def render_md(channel: Channel, kit: ChannelKit) -> str:
    pf = get_platform(channel.platform)
    lines = [
        f"# Dựng kênh {channel.code} ({pf.name})", "",
        f"Ngách: {channel.niche or 'tổng hợp'}. Bắt đầu đăng: điền ngày vào `aff channel-add {channel.code} {channel.platform} --started-on YYYY-MM-DD`.", "",
        "## Tên kênh (chọn 1)", *[f"- {n}" for n in kit.names], "",
        "## Tên người dùng (chọn 1 còn trống)", *[f"- @{h}" for h in kit.handles], "",
        "## Bio", kit.bio, "",
        "## Giới thiệu trang", kit.page_about, "",
        "## Video đầu tiên", *[f"- {x}" for x in kit.intro_ideas], "",
        "## Ảnh", f"- Ảnh đại diện: {kit.avatar or '(chưa tạo được, dùng mô tả bên dưới)'}", f"  - {kit.avatar_prompt}",
        f"- Ảnh bìa: {kit.cover or '(chưa tạo được)'}", f"  - {kit.cover_prompt}", "",
        "## Nuôi kênh 14 ngày", *[f"- [ ] {x}" for x in kit.warmup], "",
        f"Link: {pf.link_hint}", f"Nhãn AI: {pf.ai_label}", "",
    ]
    return "\n".join(lines)
