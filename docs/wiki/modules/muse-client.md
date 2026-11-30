---
title: Module muse-client và đo quota
summary: MuseClient gọi muse-bridge (chat JSON, vision, ảnh, video job từ ảnh thật, giọng), ghi mỗi lần gọi vào muse_usage; muse-probe đo % quota mỗi lần gọi để biết mỗi tài khoản làm được bao nhiêu.
status: partial
sources: [backend/providers/base.py, backend/providers/muse.py, backend/providers/usage.py, backend/quota/probe.py]
updated: 2026-11-30
---

# Module muse-client và đo quota

## Protocol (`providers/base.py`)
`LLMProvider.complete` · `ImageProvider.generate_image` · `VideoGenProvider.generate_video(I2VRequest)` · `TTSProvider.synthesize` · `VLMProvider.ask` (nhận một hoặc nhiều ảnh). Trả `GenResult(path, cost_usd, meta)`; Muse có `cost_usd = 0`.

## `MuseClient` (`providers/muse.py`)
- Cài đủ các Protocol trên bằng các endpoint ở [muse-bridge](../architecture/muse-bridge.md). Ảnh local được gửi dạng data URI.
- Video: `POST /v1/videos` với `first_frame`, hỏi trạng thái mỗi 5 giây tới `completed`, tải `/content`.
- Lỗi → `MuseError(status, code)`; mỗi lần gọi (thành công hay lỗi) ghi một dòng `muse_usage` qua `db_recorder`.
- `admin_state`, `refresh_usage`: đọc quota các tài khoản (chỉ gọi được từ chính máy chạy bridge).

## Đo quota (`aff muse-probe`)
1. Đặt muse-bridge ở chế độ **Dùng lần lượt** để mọi lần gọi rơi vào một tài khoản.
2. `aff muse-probe --kind video --count 3 --image anh_sp.jpg` (tương tự `chat`, `image`, `speech`).
3. Lệnh đọc % đã dùng trước/sau, in "% mỗi lần gọi" và "khoảng N lần mỗi kỳ quota cho 1 tài khoản".

Không còn là điều kiện qua tuần 1 (D10 trong [decisions](../architecture/decisions.md)); giữ lệnh để ước tính cần bao nhiêu tài khoản.

## Liên quan
- [muse-bridge](../architecture/muse-bridge.md) · [decisions](../architecture/decisions.md) D4 · [cli](cli.md)
