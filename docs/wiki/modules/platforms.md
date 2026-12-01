---
title: Nền tảng đăng và lịch đăng
summary: Cấu hình từng nền tảng (TikTok, Shopee Video, Reels, Shorts, Instagram, Threads) - caption, hashtag, chỗ để link, CTA, giờ vàng, nhãn AI - và cách rải giờ đăng cho từng video.
status: done
sources: [backend/content/platforms.py, backend/pipeline/runner.py, backend/review/service.py]
updated: 2026-12-01
---

# Nền tảng đăng và lịch đăng

`backend/content/platforms.py` giữ `PLATFORMS` (khoá = `channels.platform`); nền tảng lạ dùng `DEFAULT`.

| Nền tảng | Caption | Hashtag | Link | CTA trong video | Giờ vàng mặc định |
|---|---|---|---|---|---|
| `tiktok` | 150 | 5 | ghim comment | Link ở bình luận ghim | 11:30 12:30 18:30 20:00 21:00 22:00 |
| `shopee_video` | 150 | 4 | gắn sản phẩm khi đăng | Bấm giỏ hàng ở góc video | 12:00 19:30 20:30 21:30 |
| `facebook` | 300 | 3 | comment đầu + ghim | Link ở bình luận đầu | 07:30 11:30 19:30 21:00 |
| `youtube` | 90 (là tiêu đề) | 3, luôn có `#shorts` | ghim comment | Link ở bình luận ghim | 12:00 17:30 20:00 22:00 |
| `instagram` | 220 | 5 | ghim comment / bio | Link ở bình luận ghim | 08:00 12:00 19:00 21:00 |
| `threads` | 400 | 1 | trả lời đầu tiên | Link ở bình luận | 08:00 12:00 20:00 |

Giờ vàng là điểm khởi đầu theo kinh nghiệm chung, chưa có số liệu; chỉnh theo kênh bằng `aff channel-add ... --hours "11:30,19:00"`.

## Dùng ở đâu
- Kịch bản: prompt nói nền tảng, kiểu caption, độ dài, câu cuối theo `cta`.
- Ghép video: chữ CTA 2,5 giây cuối = `cta` (`ComposeOptions.cta_text`).
- Hàng chờ (`_finish_queue`): `caption.txt` = `format_caption` (cắt ở ranh giới từ, giới hạn hashtag, luôn giữ `#shopee`, thêm `extra_tags`).
- Lịch đăng (`assign_slot`): các video của kênh trong ngày xếp theo id, nhận giờ từ `spread_slots(giờ kênh, max(số video, daily_quota))`: ít bài thì chọn giờ vàng cách đều, nhiều bài hơn số giờ vàng thì thêm bài lệch +20, +40 phút. Lưu ở `videos.post_slot`.
- Trang duyệt: thẻ video hiện giờ đăng, tên nền tảng, chỗ để link và việc gắn nhãn AI; danh sách xếp theo giờ đăng.

## Liên quan
- [channels](../business/channels.md) · [review-and-post](../workflows/review-and-post.md) · [production](production.md) · [content-rules](../business/content-rules.md)
