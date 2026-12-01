---
title: Tổng quan kiến trúc
summary: future là xưởng chạy đêm (Python + FastAPI + SQLite + worker) 6 bước, gọi muse-bridge qua HTTP; người chỉ duyệt và đăng; đối soát subid quay vòng về chấm điểm sản phẩm.
status: partial
sources: [backend/cli.py, backend/core/models.py, backend/pipeline/planner.py, backend/providers/muse.py, backend/review/service.py]
updated: 2026-12-01
---

# Tổng quan kiến trúc

```
 Shopee Affiliate (CSV / Open API)          muse-bridge (localhost:3939/v1)
            │                                          │ chat, ảnh, video, giọng
            ▼                                          ▼
 ┌──────────────────────────── future (worker chạy đêm) ────────────────────────┐
 │ 1 sourcing → 2 links → 3 content → 4 media → 5 compose → 6 queue           │
 └──────────────────────────────────────────────────────────────────────────────┘
            │ UI web (FastAPI)
            ▼
     Vợ duyệt + đăng tay  →  10–20 kênh  →  đơn hàng  →  reconcile ──┐
            ▲                                                         │
            └────────── điểm sản phẩm/ngành/mẫu cho hôm sau ◀─────────┘
```

## Module dự kiến

| Module | Việc | Ghi chú |
|---|---|---|
| `sourcing` | Nhập và chấm điểm sản phẩm | Adapter `ProductSource`: CSV trước, Open API sau |
| `links` | Tạo link subid, xuất CSV | Một link mỗi video |
| `content` | Kịch bản, caption, hashtag | Muse chat JSON mode; 5–8 mẫu xoay vòng |
| `media` | Clip từ ảnh thật, ảnh bối cảnh, giọng, chấm hình | Adapter `MuseProvider` theo Protocol |
| `compose` | Ghép video 9:16 15–30 giây | FFmpeg: clip + giọng + phụ đề + giá + CTA |
| `review` + `app` | Hàng chờ đăng theo kênh, UI duyệt/đăng | Đã có: FastAPI + một trang HTML ([review-and-post](../workflows/review-and-post.md)) |
| `reconcile` | Nhập báo cáo hoa hồng, khớp subid | Cập nhật điểm cho `sourcing` |
| `worker` | State machine theo bước, chạy lại khi tắt máy | Mẫu từ video-auto |
| `publishers` | Chỗ cắm đăng tự động sau này | Mặc định "soạn sẵn, người bấm" |

## Liên quan
- [decisions](decisions.md) — vì sao chọn như vậy
- [data-model](data-model.md) — bảng dữ liệu
- [daily-run](../workflows/daily-run.md) — luồng chạy đêm
- [muse-bridge](muse-bridge.md) — nhà máy ảnh/video/giọng
