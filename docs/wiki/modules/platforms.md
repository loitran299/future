---
title: Nền tảng đăng và lịch đăng
summary: Cấu hình từng nền tảng (TikTok, Shopee Video, Reels, Shorts, Instagram, Threads) - caption, hashtag, chỗ để link, CTA, giờ vàng, nhãn AI - nhãn #quangcao, giới hạn bài khi nuôi kênh mới, và cách rải giờ đăng.
status: done
sources: [backend/content/platforms.py, backend/pipeline/runner.py, backend/pipeline/planner.py, backend/review/service.py]
updated: 2026-12-23
---

# Nền tảng đăng và lịch đăng

`backend/content/platforms.py` giữ `PLATFORMS` (khoá = `channels.platform`); nền tảng lạ dùng `DEFAULT`.

| Nền tảng | Caption | Hashtag | Link | CTA trong video | Giờ vàng mặc định |
|---|---|---|---|---|---|
| `tiktok` | 150 | 5 | chỉ ở bio (tài khoản doanh nghiệp, > 1.000 follower) | Link ở bio kênh | 12:00 20:00 21:30 |
| `shopee_video` | 150 | 4 | gắn 1–3 sản phẩm khi đăng | Bấm giỏ hàng ở góc video | 12:00 19:30 20:30 21:30 |
| `facebook` | 300 | 3 | comment đầu + ghim, không để trong caption | Link ở bình luận đầu | 11:30 19:30 21:00 |
| `youtube` | 90 (là tiêu đề) | 3, luôn có `#shorts` | YouTube Shopping (link Shorts không bấm được) | Bấm vào sản phẩm được gắn | 12:00 17:30 20:00 22:00 |
| `instagram` | 220 | 5 | ghim comment / bio | Link ở bình luận ghim | 08:00 12:00 19:00 21:00 |
| `threads` | 400 | 1 | trả lời đầu tiên | Link ở bình luận | 08:00 12:00 20:00 |

Nền tảng chính: TikTok và Facebook, 1–2 bài/kênh/ngày (Loi chốt 01/12; 2 bài thì đăng giờ vàng đầu và cuối). Theo nghiên cứu 01/12 ([platform-rules](../research/platform-rules.md)): nhãn AI là bắt buộc trên TikTok, Shopee Video, YouTube (nội dung trông thật), Meta; thẻ video ghi việc cần bật. Giờ vàng là điểm khởi đầu, chưa có số liệu riêng; chỉnh theo kênh bằng `aff channel-add ... --hours "11:30,19:00"`.

## Nhãn quảng cáo và nuôi kênh
- `AFF_AD_TAG` (mặc định `#quangcao`) luôn đứng đầu hashtag của caption, không tính vào giới hạn: dấu hiệu nhận diện quảng cáo theo Luật Quảng cáo sửa đổi (từ 01/01/2026). Để trống nếu không muốn.
- Kênh mới: trong `AFF_WARMUP_DAYS` (14) ngày đầu từ `channels.started_on` (trống = ngày thêm kênh) chỉ làm `AFF_WARMUP_QUOTA` (1) video/ngày (`effective_quota`, dùng ở planner và lịch đăng). Đặt ngày bắt đầu: `aff channel-add ... --started-on YYYY-MM-DD`.
- Kênh bị ghi vi phạm thì nghỉ hoặc giảm còn 1 video/ngày ([ops-page](ops-page.md)).

## Dùng ở đâu
- Kịch bản: prompt nói nền tảng, kiểu caption, độ dài, câu cuối theo `cta`.
- Ghép video: chữ CTA 2,5 giây cuối = `cta` (`ComposeOptions.cta_text`).
- Hàng chờ (`_finish_queue`): `caption.txt` = `format_caption` (cắt ở ranh giới từ, giới hạn hashtag, luôn giữ `#shopee`, thêm `extra_tags`).
- Lịch đăng (`assign_slot`): các video của kênh trong ngày xếp theo id, nhận giờ từ `spread_slots(giờ kênh, max(số video, daily_quota))`: ít bài thì chọn giờ vàng cách đều, nhiều bài hơn số giờ vàng thì thêm bài lệch +20, +40 phút. Lưu ở `videos.post_slot`.
- Trang duyệt: thẻ video hiện giờ đăng, tên nền tảng, chỗ để link và việc gắn nhãn AI; danh sách xếp theo giờ đăng.

## Liên quan
- [channels](../business/channels.md) · [review-and-post](../workflows/review-and-post.md) · [production](production.md) · [content-rules](../business/content-rules.md)
