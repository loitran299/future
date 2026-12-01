"""Đặc điểm từng nền tảng đăng: caption, hashtag, chỗ để link, lời kêu gọi, giờ vàng, nhãn AI.

Nguồn và độ tin cậy: docs/wiki/research/platform-rules.md (nghiên cứu 01/12/2026).

Dùng cho: lời dặn khi viết kịch bản, chữ CTA trong video, caption.txt của từng kênh, lịch
đăng và gợi ý trên trang duyệt. Giờ vàng là điểm khởi đầu theo kinh nghiệm chung; khi có
số liệu đối soát thì chỉnh `post_hours` của từng kênh.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    key: str
    name: str
    caption_max: int  # số ký tự caption giữ lại (không tính hashtag)
    hashtags_max: int
    link_hint: str  # người đăng để link ở đâu
    cta: str  # chữ CTA hiện trong video và câu cuối lời đọc
    golden_hours: tuple[str, ...]
    ai_label: str  # việc cần làm với nhãn nội dung AI
    style: str  # dặn thêm khi viết caption
    extra_tags: tuple[str, ...] = ()


PLATFORMS: dict[str, Platform] = {
    p.key: p
    for p in [
        Platform("tiktok", "TikTok", 150, 5, "Link Shopee chỉ đặt được ở bio (cần tài khoản doanh nghiệp, trên 1.000 follower); "
                 "chưa đủ điều kiện thì chỉ đăng để nuôi kênh. Giỏ vàng chỉ gắn hàng TikTok Shop.",
                 "Link ở bio kênh", ("12:00", "12:45", "20:00", "21:00", "22:00"),
                 "Bật 'Nội dung do AI tạo' trong phần cài đặt bài đăng.", "caption ngắn, bắt trend, 1–2 emoji"),
        Platform("shopee_video", "Shopee Video", 150, 4, "Gắn 1–3 sản phẩm đúng video khi đăng (cần ≥ 5 video công khai trong 30 ngày, "
                 "đã xác minh CCCD + ngân hàng); không cần comment link.",
                 "Bấm giỏ hàng ở góc video", ("12:00", "19:30", "20:30", "21:30"),
                 "Bật 'AI-generated label' (không khai bị trừ điểm và gỡ video).", "caption nêu lợi ích chính và giá"),
        Platform("facebook", "Facebook Reels", 300, 3, "Dán link vào bình luận đầu tiên và ghim; không để link trong caption.",
                 "Link ở bình luận đầu", ("07:30", "11:30", "19:30", "21:00"),
                 "Chọn nhãn 'Thông tin AI' nếu Facebook hỏi.", "caption kể chuyện 2–3 câu, thân mật"),
        Platform("youtube", "YouTube Shorts", 90, 3, "Gắn sản phẩm qua YouTube Shopping (liên kết Shopee); link trong mô tả/bình luận Shorts không bấm được.",
                 "Bấm vào sản phẩm được gắn", ("12:00", "17:30", "20:00", "22:00"),
                 "Chọn 'Nội dung bị thay đổi hoặc tổng hợp' = Có.", "câu đầu là tiêu đề dưới 90 ký tự", ("#shorts",)),
        Platform("instagram", "Instagram Reels", 220, 5, "Dán link vào bình luận rồi ghim, hoặc để ở bio.",
                 "Link ở bình luận ghim", ("08:00", "12:00", "19:00", "21:00"),
                 "Bật nhãn 'AI info' khi đăng.", "caption ngắn, thẩm mỹ, 2 emoji"),
        Platform("threads", "Threads", 400, 1, "Để link trong bài trả lời đầu tiên của chính mình.",
                 "Link ở bình luận", ("08:00", "12:00", "20:00"),
                 "Gắn nhãn AI nếu được hỏi.", "giọng trò chuyện, như kể với bạn"),
    ]
}
DEFAULT = Platform("other", "Khác", 200, 5, "Dán link vào bình luận rồi ghim.", "Link ở bình luận ghim",
                   ("12:00", "19:30", "21:00"), "Gắn nhãn AI nếu nền tảng yêu cầu.", "caption ngắn 1–2 câu")


def get_platform(key: str) -> Platform:
    return PLATFORMS.get((key or "").strip().lower(), DEFAULT)


def format_caption(caption: str, hashtags: list[str], platform: Platform, ad_tag: str = "") -> str:
    """Caption + hashtag đã cắt theo giới hạn nền tảng (cắt ở ranh giới từ).

    `ad_tag` (vd #quangcao) luôn đứng đầu phần hashtag và không tính vào giới hạn.
    """
    text = " ".join(caption.split())
    if len(text) > platform.caption_max:
        text = text[: platform.caption_max].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    tags: list[str] = []
    for t in [*platform.extra_tags, *hashtags]:
        if t.lower() not in [x.lower() for x in tags]:
            tags.append(t)
    if "#shopee" in [t.lower() for t in hashtags] and "#shopee" not in [t.lower() for t in tags[: platform.hashtags_max]]:
        tags.insert(len(platform.extra_tags), "#shopee")  # luôn giữ #shopee
    tags = tags[: platform.hashtags_max]
    if ad_tag and ad_tag.lower() not in [t.lower() for t in tags]:
        tags.insert(0, ad_tag)
    return f"{text}\n\n{' '.join(tags)}\n" if tags else f"{text}\n"


def _minutes(hhmm: str) -> int:
    h, m = hhmm.strip().split(":")
    return int(h) * 60 + int(m)


def parse_hours(text: str) -> tuple[str, ...]:
    """'11:30, 19:00' -> ('11:30', '19:00'); bỏ giờ sai, sắp xếp tăng dần."""
    out = set()
    for part in (text or "").replace(";", ",").split(","):
        try:
            m = _minutes(part)
        except ValueError:
            continue
        if 0 <= m < 24 * 60:
            out.add(f"{m // 60:02d}:{m % 60:02d}")
    return tuple(sorted(out))


def spread_slots(hours: tuple[str, ...], n: int) -> list[str]:
    """n giờ đăng theo giờ vàng, rải đều; nhiều bài hơn số giờ vàng thì thêm bài cách giờ vàng 20, 40... phút."""
    if n <= 0 or not hours:
        return []

    def pick(k: int) -> list[str]:
        if k == 1:
            return [hours[len(hours) // 2]]
        return [hours[round(i * (len(hours) - 1) / (k - 1))] for i in range(k)]

    out: list[str] = []
    shift = 0
    while len(out) < n:
        k = min(n - len(out), len(hours))
        for h in pick(k):
            m = min(_minutes(h) + shift, 24 * 60 - 1)
            out.append(f"{m // 60:02d}:{m % 60:02d}")
        shift += 20
    return sorted(out)
