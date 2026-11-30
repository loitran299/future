---
title: muse-bridge
summary: API kiểu OpenAI tại localhost:3939/v1 (chat JSON, vision, ảnh, video job có first_frame, giọng mp3, batch ≤100 mục); mỗi tài khoản 1 việc/lúc, quota tuần; ước lượng ~6 lượt gọi/video.
updated: 2026-11-30
---

# muse-bridge

Repo `loitran299/muse-bridge` (Node + Playwright) điều khiển Muse web và mở API kiểu OpenAI. future chỉ gọi HTTP.

## Endpoint future dùng

| Việc | Endpoint |
|---|---|
| Kịch bản, caption (JSON) | `POST /v1/chat/completions` + `response_format: json_object` |
| Chấm hình | `POST /v1/chat/completions` kèm `image_url` |
| Ảnh bối cảnh | `POST /v1/images/generations` |
| Clip từ ảnh sản phẩm | `POST /v1/videos` (job ngầm, `first_frame`) → `GET /v1/videos/{id}` → `/content` |
| Giọng đọc | `POST /v1/audio/speech` (mp3; không chọn được voice) |
| Cả lô ban đêm | `POST /v1/batches` (≤ 100 mục/batch) |

## Số liệu (theo README muse-bridge)
- Clip ~45 giây, giọng 30–40 giây, chat ngắn 4–6 giây.
- Mỗi tài khoản xử lý 1 request mỗi lúc; nhiều tài khoản chạy song song (`MAX_CONCURRENT`).
- Mỗi trình duyệt 200–400MB RAM; máy 32GB chạy 8–10 tài khoản song song thoải mái.
- Quota theo tuần mỗi tài khoản; hết thì bridge tự chuyển tài khoản, hết sạch trả 503.

## Ước lượng mỗi video
~6 lượt gọi (1 kịch bản, 2–3 clip, 0–1 ảnh, 1 giọng, 1 chấm hình), ~3–4 phút thời gian Muse. 100 video ≈ 600 lượt/ngày. Video lai giảm còn ~3 lượt.

## Kết quả đo quota
Chưa đo. Chạy `aff muse-probe` ([muse-client](../modules/muse-client.md)) trên máy chạy bridge rồi ghi kết quả vào đây.

## Liên quan
- [overview](overview.md) · [daily-run](../workflows/daily-run.md) · [risks](../risks.md)
