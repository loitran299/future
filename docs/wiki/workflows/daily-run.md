---
title: Luồng chạy đêm
summary: 6 bước máy làm mỗi đêm - săn SP, link subid, kịch bản, clip + giọng, ghép video, hàng chờ theo kênh. Mỗi bước có trạng thái riêng để chạy lại.
status: partial
sources: [backend/pipeline/planner.py, backend/links/files.py, backend/pipeline/runner.py]
updated: 2026-12-23
---

# Luồng chạy đêm

1. **Săn sản phẩm.** Lấy từ nguồn ([shopee-affiliate](../business/shopee-affiliate.md)); chấm điểm theo % hoa hồng, đã bán, rating, giá 50k–500k, điểm đối soát; bỏ sản phẩm đã làm trong 14 ngày.
2. **Tạo link.** Mỗi video một link subid; xuất CSV ngày.
3. **Viết kịch bản.** Hook 3 giây, 3–5 câu nói, caption, hashtag; xoay vòng 5–8 mẫu (review nhanh, so sánh, top 3, mẹo dùng, trước/sau).
4. **Tạo hình + giọng.** Ảnh thật làm `first_frame` cho clip; ảnh bối cảnh nếu cần; giọng đọc; chấm hình để loại clip làm sai sản phẩm.
5. **Ghép video.** FFmpeg 9:16, 15–30 giây: clip + giọng + phụ đề + giá + CTA.
6. **Hàng chờ.** Gán video vào kênh đúng ngách, mỗi kênh một biến thể; đếm đủ số bài/kênh.

Hiện có code: bước 1–2 bằng CSV (`aff import-products`, `aff plan-day`, `aff import-links`, xem [links](../modules/links.md)) hoặc tự động qua [Open API](../modules/shopee-api.md), bước 3–6 (`aff make`, xem [production](../modules/production.md)). Trước khi chạy nên `aff doctor --deep`. Cả đêm một nút trên [trang Vận hành](../modules/ops-page.md) hoặc một lệnh: `aff night` (tự kiểm tra máy, báo Telegram, xem [ops](../modules/ops.md)) (Task Scheduler qua `scripts/night.ps1`, xem [cli](../modules/cli.md)).

Lỗi một bước: thử lại, rồi đánh dấu `needs_review`, không làm hỏng cả lô. Tắt máy giữa chừng thì chạy tiếp từ bước dở.

## Liên quan
- [overview](../architecture/overview.md) · [muse-bridge](../architecture/muse-bridge.md) · [review-and-post](review-and-post.md)
