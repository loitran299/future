---
title: Vận hành - doctor, kiểm tra video, báo Telegram
summary: aff doctor kiểm tra máy (ffmpeg + libass, muse-bridge, ổ đĩa, kênh, sản phẩm, Telegram); QC sau khi ghép (thời lượng, 9:16, có tiếng, im lặng dài); cảnh báo video gần giống nhau giữa các kênh (dHash khung hình); aff night tự kiểm tra trước và báo Telegram khi dừng, lỗi hoặc xong.
status: done
sources: [backend/pipeline/night.py, backend/ops/doctor.py, backend/ops/qc.py, backend/ops/dedup.py, backend/cli.py, backend/pipeline/runner.py]
updated: 2026-12-23
---

# Vận hành

## `aff doctor [--deep]`
| Mục | LỖI khi | CHÚ Ý khi |
|---|---|---|
| ffmpeg, ffprobe | không thấy | |
| ffmpeg có libass | không có filter `ass` (phụ đề không vẽ được) | |
| ổ đĩa (`AFF_OUTPUT_DIR`) | còn < 1 GB | còn < 5 GB |
| kênh đang bật | 0 kênh | |
| sản phẩm điểm > 0 | 0 | ít hơn 3 × số video/ngày |
| muse-bridge `GET /v1/models` | không gọi được | |
| `--deep`: muse chat, giọng đọc | gọi thử lỗi | |
| nhạc nền, Telegram, Shopee Open API | | thiếu file nhạc / chưa cấu hình |

Có mục LỖI thì lệnh thoát mã 1.

## Kiểm tra video sau khi ghép (`check_video`)
Bật bằng `AFF_QC_VIDEO` (mặc định bật). Sau bước ghép, video phải: dài 5–65 giây, đúng `AFF_VIDEO_WIDTH`×`AFF_VIDEO_HEIGHT`, có tiếng, không có đoạn im lặng > 3 giây (`silencedetect` −45 dB). Không đạt thì bước ghép báo lỗi → thử lại → quá `AFF_MAX_ATTEMPTS` thì `failed`, video hỏng không vào hàng chờ.

## Kiểm tra video trùng (`dedup.py`)
Bật bằng `AFF_DEDUP_CHECK` (mặc định bật). Sau khi ghép, lấy 3 khung ở 20%, 50%, 80% thời lượng, tính dHash 64 bit mỗi khung, lưu vào `videos.frame_hash`. So với video còn hiệu lực (composed/queued/approved/posted) trong 30 ngày: nếu cả 3 khung lệch ≤ 8 bit thì ghi `videos.dup_of` = id video giống nhất. Trang duyệt hiện "⚠ Gần giống video v…"; người quyết định bỏ hay giữ, máy không tự chặn.

## Chạy đêm (`aff night`)
- Trước khi chạy: `run_doctor` (không `--deep`); có LỖI thì dừng, gửi Telegram "KHÔNG chạy" kèm lý do.
- Lỗi giữa chừng: gửi Telegram "dừng giữa chừng" rồi thoát lỗi.
- Xong: gửi tóm tắt (số video theo trạng thái, thời gian, tối đa 10 video `failed` kèm lỗi). Tắt kiểm tra trong code test bằng `check=False`.
- Telegram cấu hình bằng `AFF_TELEGRAM_BOT_TOKEN`, `AFF_TELEGRAM_CHAT_ID` trong `.env` trên máy ([reconcile](../workflows/reconcile.md)).

## Liên quan
- [cli](cli.md) · [daily-run](../workflows/daily-run.md) · [production](production.md) · [improvements](../research/improvements.md) (mục 8)
