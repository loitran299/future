---
title: Mô hình dữ liệu
summary: Bảng SQLite (products, affiliate_links, videos, channels, posts, commission, muse_usage) và cấu trúc thư mục output theo ngày.
status: partial
sources: [backend/core/models.py, backend/core/db.py]
updated: 2026-12-23
---

# Mô hình dữ liệu

Đã có trong `backend/core/models.py`: `products`, `channels`, `videos` (`VideoStatus`: planned → link_ready → scripted → media_ready → composed → queued → approved/rejected → posted, hoặc failed), `affiliate_links`, `video_item` (sản phẩm thêm của video nhiều sản phẩm: video_id, product_id, position, short_link; chung subid với video), `posts`, `commission` (tên bảng thật, số ít), `muse_usage`. `products` có thêm `orders`, `commission_earned_vnd` (từ đối soát). `videos` còn có `kind` (single/multi), `hook_pattern`, `frame_hash` (dHash 3 khung), `dup_of` (video gần giống), `attempts`, `error`, `workdir`, `reject_reason`, `post_slot` (giờ nên đăng); `channels` có `voice_style`, `video_style`, `post_hours`, `started_on`, `keywords` (săn sản phẩm), `slow_until`, `paused_until`. `violation`: channel_id, happened_on, kind, note.

Migration: `init_db` tự thêm cột mới (có mặc định) vào bảng SQLite đã có; không đổi/xoá cột (D11).

| Bảng | Nội dung chính |
|---|---|
| `products` | id Shopee, tên, giá, ảnh, % hoa hồng, đã bán, rating, ngành, điểm, lần dùng gần nhất |
| `affiliate_links` | product_id, video_id, subid, short link, ngày tạo |
| `videos` | product_id, channel_id, mẫu kịch bản, trạng thái từng bước, đường dẫn file, lý do bị loại |
| `channels` | nền tảng, tên kênh, ngách, giọng, số bài/ngày tối đa, đang bật |
| `posts` | video_id (duy nhất), channel_id, `posted_at`, `url`, `ai_labeled`, `comment_pinned` |
| `commission` | order_id + item_key (duy nhất), subid, video_id, channel_code, status (pending/completed/cancelled), status_raw, order_value_vnd, commission_vnd, ordered_at; nhập từ báo cáo Shopee ([reconcile](../workflows/reconcile.md)) |
| `muse_usage` | ngày, loại gọi (chat/ảnh/video/giọng), số lượt, lỗi, thời gian |

## Thư mục ra

```
output/YYYY-MM-DD/
  links_YYYY-MM-DD.csv
  <kênh>/v<video_id>/video.mp4, thumb.jpg, caption.txt, comment.txt, link.txt, script.json, media.json, ...
```

`output/`, `data/` và `*.db` không commit.

## Liên quan
- [overview](overview.md) · [reconcile](../workflows/reconcile.md) · [shopee-affiliate](../business/shopee-affiliate.md)
