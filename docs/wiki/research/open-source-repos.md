---
title: Repo mã nguồn mở tham khảo
summary: 15 repo/API về tạo video ngắn, phụ đề từng từ, dựng theo template, lịch đăng, hàng đợi job; mỗi repo ghi license và kỹ thuật đáng chép cho future.
status: planned
updated: 2026-12-01
---

# Repo mã nguồn mở tham khảo

Nghiên cứu ngày 01/12/2026. Số sao lấy từ trang GitHub tại thời điểm đó (khoảng). **AGPL/GPL: chỉ học ý tưởng, không chép code.** Đề xuất rút ra ở [improvements](improvements.md).

## Bộ tạo video ngắn

| Repo | Sao · License | Đáng học |
|---|---|---|
| [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | ~143k · MIT | Phụ đề theo timestamp của TTS hoặc faster-whisper (`subtitle_provider`); phụ đề từng từ; `--batch-file` kiểm tra cả lô trước khi chạy, task lỗi không dừng lô, xuất tóm tắt JSON; ken burns cho ảnh tĩnh |
| [MoneyPrinterV2](https://github.com/FujiwaraChoki/MoneyPrinterV2) | ~32k · **AGPL** | Cấu hình và lịch riêng mỗi tài khoản. Phần đăng dùng trình duyệt tự động: trái D6 |
| [ShortGPT](https://github.com/RayVentura/ShortGPT) | ~8k · MIT | `EditingEngine`: bản dựng mô tả bằng JSON nhiều block, LLM sinh được; lưu biến trung gian để chạy tiếp từ bước dở |
| [short-video-maker](https://github.com/gyoridavid/short-video-maker) | ~1.3k · MIT | Video theo scene; API bất đồng bộ + `/health`; nhạc chọn theo tag tâm trạng; `captionPosition`; `CONCURRENCY` cho render |
| [ClipForge](https://cdn.jsdelivr.net/gh/xixihhhh/clipforge@main/README.en.md) | **AGPL** | Gần future nhất: ảnh sản phẩm → điểm bán → kịch bản → video đa nền tảng. 391 "recipe" (văn phong, cách quay, màu phụ đề, nhạc), 16 kiểu hook "3 giây vàng", luật sản phẩm hiện trong 3 giây đầu, kịch bản/SEO riêng từng nền tảng |
| [AI-Youtube-Shorts-Generator](https://github.com/SamurAIGPT/AI-Youtube-Shorts-Generator) | ~5.6k · MIT | LLM chấm 0–100 theo khung "viral" (hook, đỉnh cảm xúc): dùng để chấm hook/kịch bản trước khi render |

## Phụ đề từng từ

| Repo | Sao · License | Đáng học |
|---|---|---|
| [stable-ts](https://github.com/jianfch/stable-ts) | ~2.3k · MIT · đã archive | `model.align(audio, text, language="vi")` căn **văn bản đã biết** vào audio (future có sẵn kịch bản); `to_ass(karaoke=True)`; `regroup` tách cụm. Ghim phiên bản |
| [whisperX](https://github.com/m-bain/whisperX) | ~25k · BSD-2 | Forced alignment wav2vec2, có model `vi` (`nguyenvulebinh/wav2vec2-base-vi-vlsp2020`), chạy CPU int8. Cần torch |
| [Remotion template-tiktok](https://github.com/remotion-dev/template-tiktok) | ~280 · Remotion License | Gom từ thành "trang" 1–3 từ, tô từ đang đọc. Làm lại được bằng ASS |

## Dựng theo template

| Repo | Sao · License | Đáng học |
|---|---|---|
| [editly](https://github.com/mifi/editly) | ~5.5k · MIT | Spec JSON5: `clips[]` → `layers[]` (title, image-overlay, ken burns `zoomDirection`), `defaults` chung, transition. Mẫu cho "template JSON → filtergraph FFmpeg" để làm video Top 3/so sánh |

## Lịch và đăng bài

| Repo/API | Sao · License | Đáng học |
|---|---|---|
| [Postiz](https://github.com/gitroomhq/postiz-app) | ~41k · **AGPL** | Lịch đa nền tảng qua OAuth chính thức, Public API + webhook. Tự host và gọi qua HTTP thì không lây AGPL, nhưng phải chạy thêm dịch vụ (Temporal + Redis) |
| [Mixpost](https://github.com/inovector/mixpost) | ~3.9k · MIT | Mô hình dữ liệu: mỗi bài một phiên bản nội dung riêng cho từng tài khoản/mạng, template có biến, nhóm hashtag lưu sẵn |
| [TikTok Content Posting API](https://developers.tiktok.com/docs/en/content-posting-api-get-started) | API chính thức | Luồng upload vào inbox: video vào nháp, người bấm đăng trong app. Khớp D6. Cần app + scope `video.upload` |
| [YouTube Data API upload](https://developers.google.com/youtube/v3/guides/uploading_a_video) | API chính thức | `videos.insert` resumable; `privacyStatus=private` + `publishAt` để YouTube tự công khai đúng giờ. Tốn nhiều quota API mỗi lần |

Phản mẫu: `wkaisertexas/tiktok-uploader` (Playwright + cookie) trái D6.

## Hàng đợi job

| Repo | License | Nhận xét |
|---|---|---|
| [huey](https://github.com/coleifer/huey) | MIT | `SqliteHuey`, retries/retry_delay, periodic crontab, lock, rate limit, không cần Redis. Chưa xác minh trên Windows |
| procrastinate, dramatiq | MIT/LGPL | Cần PostgreSQL hoặc Redis/RabbitMQ: không hợp D1 |

Phương án nhẹ hơn: giữ runner hiện tại, thêm hai giới hạn đồng thời (Muse, FFmpeg) và backoff.

## Liên quan
- [improvements](improvements.md) · [production](../modules/production.md) · [decisions](../architecture/decisions.md)
