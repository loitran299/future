---
title: Mô hình dữ liệu
summary: Bảng SQLite (products, affiliate_links, videos, channels, posts, muse_usage; commissions ở tuần 4) và cấu trúc thư mục output theo ngày.
status: partial
sources: [backend/core/models.py, backend/core/db.py]
updated: 2026-12-01
---

# Mô hình dữ liệu

Đã có trong `backend/core/models.py`: `products`, `channels`, `videos` (`VideoStatus`: planned → link_ready → scripted → media_ready → composed → queued → approved/rejected → posted, hoặc failed), `affiliate_links`, `posts`, `muse_usage`. Chưa có: `commissions` (tuần 4). `videos` còn có `attempts`, `error`, `workdir`, `reject_reason`; `channels` có `voice_style`.

Migration: `init_db` tự thêm cột mới (có mặc định) vào bảng SQLite đã có; không đổi/xoá cột (D11).

| Bảng | Nội dung chính |
|---|---|
| `products` | id Shopee, tên, giá, ảnh, % hoa hồng, đã bán, rating, ngành, điểm, lần dùng gần nhất |
| `affiliate_links` | product_id, video_id, subid, short link, ngày tạo |
| `videos` | product_id, channel_id, mẫu kịch bản, trạng thái từng bước, đường dẫn file, lý do bị loại |
| `channels` | nền tảng, tên kênh, ngách, giọng, số bài/ngày tối đa, đang bật |
| `posts` | video_id (duy nhất), channel_id, `posted_at`, `url`, `comment_pinned` |
| `commissions` | subid, đơn, giá trị, hoa hồng, trạng thái, ngày; nhập từ báo cáo Shopee |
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
