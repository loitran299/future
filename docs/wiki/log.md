---
title: Nhật ký wiki
summary: Mỗi lần sửa wiki thêm 1 dòng (mới nhất ở trên). Đọc để biết trang nào vừa đổi.
updated: 2026-12-23
---

# Nhật ký

- 2026-12-23 — Hoàn thiện tính năng: Shopee Open API (trang mới modules/shopee-api), trang Vận hành `/ops` (trang mới modules/ops-page), subid tách 3 ô Sub_id, chặn lưu bài khi chưa xác nhận nhãn AI, nhật ký vi phạm, ngày sale, ước tính sau thuế, tách luồng Muse/FFmpeg, nhạc theo tâm trạng + tự nhỏ khi có giọng. Sửa `test_multi.py` phụ thuộc ngày chạy.
- 2026-12-16 — Sửa `test_links.py` phụ thuộc ngày chạy: kênh mẫu có `started_on` cố định để không rơi vào thời gian nuôi kênh.
- 2026-12-01 — Chạy thử 5 video: thử lại ngay trong lần chạy khi một bước lỗi (`AFF_RETRY_WAIT_S`); bỏ clip AI cả lần chạy khi Muse chặn tạo video theo khu vực.
- 2026-12-01 — Kiểm tra video trùng giữa các kênh (`ops/dedup.py`, `AFF_DEDUP_CHECK`, `videos.frame_hash`/`dup_of`, cảnh báo trên trang duyệt).
- 2026-12-01 — Phụ đề từng từ kiểu karaoke (`AFF_WORD_SUBS`, `word_chunks`, màu `highlight` theo phong cách).
- 2026-12-01 — Thư viện hook + chấm hook (`content/hooks.py`, `AFF_HOOK_VARIANTS`, `videos.hook_pattern`, báo cáo `--by hook`).
- 2026-12-01 — Vận hành: `aff doctor`, kiểm tra video sau khi ghép (`AFF_QC_VIDEO`), `aff night` kiểm tra máy trước và báo Telegram. Trang mới modules/ops.
- 2026-12-01 — Bộ dựng kênh: `backend/channels/kit.py`, lệnh `aff channel-kit` (tên, bio, ảnh, checklist nuôi 14 ngày). Trang mới workflows/channel-setup.
- 2026-12-01 — Loi chốt: nền tảng chính TikTok + Facebook, 1–2 bài/kênh/ngày. Mặc định `daily_quota` = 2, giờ vàng TikTok/Facebook rút còn 3 mốc, video nhiều sản phẩm tính theo tổng số video của kênh.
- 2026-12-01 — Video nhiều sản phẩm (top N, so sánh): bảng `video_item`, `videos.kind`, `AFF_MULTI_EVERY`/`AFF_MULTI_COUNT`, mẫu `topn`/`compare`, file link nhiều dòng chung subid.
- 2026-12-01 — Nghiên cứu cải tiến: thêm research/improvements, open-source-repos, platform-rules; link từ risks, channels, content-rules. Chưa đổi code.
- 2026-12-01 — Áp dụng nghiên cứu nền tảng: chỗ để link theo nền tảng (TikTok bio, Shorts qua YouTube Shopping), nhãn AI bắt buộc, `AFF_AD_TAG` (#quangcao), giới hạn bài khi nuôi kênh mới (`AFF_WARMUP_DAYS`/`AFF_WARMUP_QUOTA`, `channels.started_on`).
- 2026-12-01 — Đa dạng hình: 5 phong cách video theo kênh (`compose/styles.py`, `channels.video_style`), thêm 4 mẫu kịch bản (pov, faq, before, first).
- 2026-12-01 — Nền tảng đăng: `backend/content/platforms.py` (caption, hashtag, CTA, giờ vàng, nhãn AI), `channels.post_hours`, `videos.post_slot`, trang duyệt xếp theo giờ đăng. Trang mới modules/platforms.
- 2026-12-01 — Tuần 4: bảng `commission`, cột `products.orders`/`commission_earned_vnd`; `backend/reconcile` (nhập báo cáo, báo cáo, Telegram), trang `/report`, lệnh `import-commissions`, `report`; điểm phản hồi + planner làm lại sản phẩm ra đơn sau 3 ngày (D12). reconcile sang `done`.
- 2026-12-01 — Tuần 3: bảng `posts`, cột `videos.reject_reason`; UI duyệt/đăng (`aff serve`, `backend/review`), nhập short link trên UI; `queue_ready`; lệnh `aff night` + `scripts/night.ps1`. review-and-post sang `done`.
- 2026-12-01 — Chạy thật lần đầu: sửa lỗi "database is locked" khi làm video song song (production); cột ảnh CSV nhận đường dẫn file trên máy (sourcing, production).
- 2026-11-30 — Tuần 2: thêm production (kịch bản, hình + giọng, ghép FFmpeg, runner, `aff make`, `aff videos`), migration thêm cột SQLite, D10–D11; quota Muse không còn là điều kiện qua tuần 1.
- 2026-11-30 — Tuần 1: thêm code khung (config, DB, models), sourcing CSV + chấm điểm, planner + subid + file link, MuseClient + đo quota, CLI `aff`, API đọc; trang modules/*; overview, data-model, daily-run sang `partial`.
- 2026-11-30 — Tạo wiki từ kế hoạch đã chốt với Loi (Claude Doc "Kế hoạch hệ thống affiliate Shopee tự động"). Thêm CLAUDE.md và test link wiki. Chưa có code.

## Liên quan
- [index](index.md) · [maintenance](maintenance.md)
