"""Phong cách hình của video: phụ đề, giá, CTA, chuyển động ảnh, tiêu đề hook.

Mỗi kênh một phong cách cố định (`channels.video_style`, trống = tự chọn theo mã kênh),
để video của các kênh khác nhau không giống nhau về hình dù cùng cách làm.
Màu theo định dạng ASS: &HAABBGGRR (AA=00 là đục).
"""

import zlib
from dataclasses import dataclass


@dataclass(frozen=True)
class VideoStyle:
    key: str
    name: str
    sub_size: int = 68
    sub_color: str = "&H00FFFFFF"
    sub_outline_color: str = "&H00000000"
    sub_back: str = "&H64000000"
    highlight: str = "&H0000E1FF"  # màu từ đang đọc khi phụ đề hiện từng từ
    sub_boxed: bool = False  # True: chữ trên nền hộp; False: viền chữ
    sub_align: int = 2  # 2 = giữa dưới, 5 = giữa màn hình
    sub_margin: float = 0.2  # khoảng cách từ mép dưới, theo tỉ lệ chiều cao
    price_color: str = "&H0000E1FF"
    price_back: str = "&H96000000"
    price_align: int = 8  # 8 = giữa trên, 7 = trái trên
    cta_color: str = "&H00FFFFFF"
    cta_back: str = "&H002D2DEE"
    motion: str = "zoom"  # zoom | pan (ảnh thật)
    hook_title: bool = False  # hook hiện chữ to ở trên trong vài giây đầu thay vì phụ đề
    upper_hook: bool = False


STYLES: dict[str, VideoStyle] = {
    s.key: s
    for s in [
        VideoStyle("classic", "Cổ điển: chữ trắng viền đen, giá vàng ở trên"),
        VideoStyle("boxed", "Hộp vàng: chữ đen trên nền vàng giữa màn hình, tiêu đề hook", sub_size=62, sub_color="&H00101010",
                   sub_back="&H0000D7FF", highlight="&H002020D0", sub_boxed=True, sub_align=5, price_color="&H00FFFFFF", price_back="&H00202020",
                   cta_back="&H00101010", hook_title=True),
        VideoStyle("clean", "Tối giản: chữ nhỏ, giá góc trái, ảnh lia ngang", sub_size=56, sub_back="&H00000000", sub_margin=0.14,
                   price_align=7, price_color="&H00FFFFFF", price_back="&H6E000000", cta_back="&H00303030", motion="pan"),
        VideoStyle("pop", "Nổi bật: chữ hồng viền trắng, hook in hoa", sub_size=72, sub_color="&H00B469FF", highlight="&H00FFFF00", sub_outline_color="&H00FFFFFF",
                   sub_align=5, price_color="&H00FFFF00", cta_back="&H00B469FF", hook_title=True, upper_hook=True),
        VideoStyle("news", "Bản tin: chữ trắng trên nền đỏ ở dưới, giá nền xanh, ảnh lia", sub_size=60, sub_back="&H002020C8",
                   sub_boxed=True, sub_margin=0.12, price_color="&H00FFFFFF", price_back="&H0050A000", cta_back="&H002020C8", motion="pan"),
    ]
}


def style_for(video_style: str, channel_code: str) -> VideoStyle:
    """Phong cách đã chọn cho kênh; trống hoặc sai tên thì chọn cố định theo mã kênh."""
    if video_style in STYLES:
        return STYLES[video_style]
    keys = sorted(STYLES)
    return STYLES[keys[zlib.crc32(channel_code.encode()) % len(keys)]]
