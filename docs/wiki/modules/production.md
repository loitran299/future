---
title: Module sản xuất video
summary: Kịch bản (Muse JSON, 10 mẫu xoay vòng), hình + giọng (ảnh thật, clip AI từ ảnh, giọng, chấm clip), ghép FFmpeg 9:16 có phụ đề/giá/CTA theo 5 phong cách hình (mỗi kênh một phong cách), runner chạy song song có retry; lệnh aff make.
status: partial
sources: [backend/content/templates.py, backend/content/script.py, backend/media/generate.py, backend/media/ffmpeg.py, backend/compose/video.py, backend/pipeline/runner.py, backend/content/platforms.py, backend/compose/styles.py, backend/ops/qc.py, backend/content/hooks.py]
updated: 2026-12-23
---

# Module sản xuất video

`aff make [--date] [--limit N] [--video ID] [--workers N] [--retry-failed]` chạy cho mọi video chưa xong của ngày. Cần muse-bridge đang chạy và `ffmpeg`/`ffprobe` trong PATH (hoặc `FFMPEG_PATH`/`FFPROBE_PATH`).

## Các bước và trạng thái (`pipeline/runner.py`)

| Bước | Từ → tới | File trong `output/<ngày>/<kênh>/v<id>/` |
|---|---|---|
| kịch bản | planned/link_ready → scripted | `script.json` |
| hình + giọng | scripted → media_ready | `img_*.jpg`, `voice.mp3`, `clip_*.mp4`, `qc_*.jpg`, `media.json` |
| ghép video | media_ready → composed | `video.mp4`, `thumb.jpg`, `subs.ass`, `caption.txt` |
| hàng chờ | composed → queued (chỉ khi đã có short link) | `link.txt`, `comment.txt` |

`queue_ready(engine, ngày, settings)` đưa mọi video `composed` đã có short link vào hàng chờ mà không gọi Muse; `import-links`, `night` và nút nhập link trên UI đều gọi hàm này.

- Lỗi một bước: `attempts += 1`, ghi `error`, rồi thử lại ngay trong cùng lần chạy (chờ `AFF_RETRY_WAIT_S`, gấp đôi sau mỗi lần lỗi); đủ `AFF_MAX_ATTEMPTS` (3) thì `failed`. Lý do: Muse hay lỗi thoáng qua (vd `no_audio` khi tạo giọng, gặp ở lần chạy thử 01/12), trước đây video bị bỏ dở tới lần chạy sau. `--retry-failed` đưa video `failed` về bước dở dựa vào file đã có.
- `AFF_WORKERS` video gọi Muse cùng lúc và `AFF_RENDER_CONCURRENCY` video ghép FFmpeg cùng lúc (`Gates`), mỗi luồng một Session + một MuseClient. `AFF_WORKERS` nên ≤ số tài khoản Muse chạy song song. Mỗi bước chạy trong `no_autoflush` và chỉ commit sau khi xong, để không giữ khóa ghi SQLite suốt lúc chờ Muse (lỗi "database is locked" lần chạy thật đầu tiên 01/12).
- File đã có thì không làm lại, nên chạy lại không tốn thêm lượt Muse.
- Video `composed` mà chưa có short link: `aff import-links` rồi `aff make` lại.

## Kịch bản (`content/`)
- 10 mẫu (`templates.py`): review, problem, reasons, tips, price, pov, faq, before, first, gift.
- **Hook** (`content/hooks.py`): Muse viết `AFF_HOOK_VARIANTS` (3) hook theo 3 kiểu khác nhau trong 8 kiểu (câu hỏi, giá, nỗi đau, kết quả trước, sai lầm, nhiều người mua, POV, mẹo), xoay vòng theo id video; một lần gọi nữa chấm 0–100 (tò mò 40, đúng sản phẩm 25, ngắn 20, không lừa dối 15), giữ hook cao nhất. Lưu `script.json` (`hook_alternatives`, `hook_scores`) và `videos.hook_pattern`; xem kiểu nào ra đơn bằng `aff report --by hook`.
- **Video nhiều sản phẩm** (`videos.kind = multi`, sản phẩm thêm ở `video_item`): mẫu riêng `topn` (3 món trở lên) hoặc `compare` (2 món); prompt liệt kê "Món 1..N", mỗi món 1 câu, tối đa `MULTI_MAX_WORDS` (95) từ. Ảnh xen kẽ từng món (`_image_urls`), giá hiện "N món chỉ từ Xđ", `comment.txt` liệt kê từng món kèm link; chỉ vào hàng chờ khi đủ link mọi món (`item_links`). Chọn mẫu ít dùng nhất trong 30 video gần nhất của kênh.
- Prompt chỉ đưa dữ liệu thật (tên, giá, ngành, đã bán, rating), cấm bịa thông số/khuyến mãi ([content-rules](../business/content-rules.md)).
- JSON: hook, lines (cắt nếu tổng > 70 từ), caption, hashtags (luôn có `#shopee`), comment, scene_prompts (tiếng Anh, giữ nguyên sản phẩm).

## Hình + giọng (`media/generate.py`)
- Tải tối đa 5 ảnh sản phẩm (cột ảnh của CSV: link http hoặc đường dẫn file trên máy). Không có ảnh → lỗi.
- Giọng: cả hook + lines, kèm `voice_style` của kênh (hoặc `AFF_VOICE_STYLE`).
- `AFF_AI_CLIPS` clip, mỗi clip lấy một ảnh thật làm `first_frame`. Muse chấm (ảnh thật vs khung giữa clip) từ 1–10; dưới `AFF_QC_MIN_SCORE` hoặc lỗi tạo clip thì bỏ clip, ghi lý do vào `media.json`.
- Muse trả lỗi chặn tạo video theo tài khoản/khu vực ("not available ... country or region", gặp ngày 01/12) thì cả lần chạy bỏ clip AI, dùng ảnh thật zoom/pan, khỏi chờ vài phút mỗi clip. Mỗi lần `run_day` mới lại thử tạo video.

## Ghép (`compose/video.py`)
- Dài = giọng + 0,8 giây. Xen kẽ clip AI và ảnh thật zoom/pan (2,5–4 giây/ảnh); khung không 9:16 đặt giữa nền mờ.
- ASS: phụ đề theo câu (thời gian chia theo số ký tự), giá vàng ở trên, CTA đỏ 2,5 giây cuối ở dưới, chữ theo nền tảng ([platforms](platforms.md)).
- Sau khi ghép: kiểm tra video (`AFF_QC_VIDEO`, [ops](ops.md)); không đạt thì bước ghép lỗi, video không vào hàng chờ.
- Phụ đề từng từ (`AFF_WORD_SUBS`, mặc định bật): mỗi câu cắt thành cụm 1–3 từ (dấu câu kết thúc cụm), chữ to hơn 25%, từ đang đọc tô màu `highlight` của phong cách (ASS `\kf`). Thời gian mỗi từ ước theo số ký tự trên độ dài giọng; chưa căn bằng nhận dạng giọng (whisper) nên có thể lệch nhẹ.
- Phong cách hình (`compose/styles.py`, `channels.video_style`, trống = chọn cố định theo mã kênh): `classic` (chữ trắng viền đen), `boxed` (hộp vàng giữa màn hình + tiêu đề hook), `clean` (chữ nhỏ, giá góc trái, ảnh lia ngang), `pop` (chữ hồng, hook in hoa), `news` (nền đỏ ở dưới, ảnh lia). Mỗi phong cách đổi cỡ/màu/vị trí phụ đề, giá, CTA, kiểu chuyển động ảnh (zoom/lia) và có hay không tiêu đề hook 2 giây đầu. Font `AFF_FONT_NAME` (Arial).
- Nhạc nền: một mp3 trong `AFF_MUSIC_DIR/<tâm trạng>` (`vui`, `nhe`, `sang`, `soi`, theo `Template.mood`), không có thì lấy bài ở ngoài. Âm lượng `AFF_MUSIC_VOLUME`, tự nhỏ xuống khi có giọng (`sidechaincompress`).

## Liên quan
- [daily-run](../workflows/daily-run.md) · [muse-client](muse-client.md) · [cli](cli.md) · [data-model](../architecture/data-model.md)
