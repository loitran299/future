---
title: Trang Vận hành
summary: Trang /ops (aff serve) làm mọi việc không cần gõ lệnh - chạy trọn một ngày, thêm/sửa kênh, nhập sản phẩm, kiểm tra máy, ghi vi phạm; việc chạy nền có nhật ký và nút Dừng.
status: done
sources: [backend/app/ops.py, backend/app/jobs.py, backend/app/static/ops.html, backend/channels/service.py, backend/pipeline/night.py, backend/pipeline/campaign.py, backend/ops/lock.py]
updated: 2026-12-23
---

# Trang Vận hành

Mở `http://127.0.0.1:8100/ops` sau khi chạy `aff serve`.

- **Làm video**: chọn ngày đăng (từ trưa trở đi mặc định là ngày mai) rồi bấm *Chạy trọn một ngày* (giống `aff night`). Các nút khác: làm tiếp video dở, làm lại video lỗi, chỉ lên kế hoạch; có Open API thì thêm săn sản phẩm, tạo short link, kéo hoa hồng.
- Mỗi lúc một việc (`JobRunner`). *Dừng* chờ bước đang làm xong, video giữ nguyên bước để lần sau làm tiếp. Nhật ký nằm trong bộ nhớ, tắt `aff serve` là mất và việc đang chạy cũng dừng.
- `run_lock` (`data/run.lock`): chạy đêm, `aff make` và nút trên web không làm video cùng lúc.
- **Kiểm tra máy**: như `aff doctor` ([ops](ops.md)).
- **Kênh**: thêm, sửa, tắt; cột "Video cho ngày đã chọn" là số thực tế sau khi tính nuôi kênh và vi phạm.
- **Vi phạm** (`violation`, `aff violation-add`): ghi cảnh báo nền tảng gửi; kênh nghỉ số ngày đã chọn (`paused_until`), rồi còn 1 video/ngày trong `AFF_VIOLATION_SLOW_DAYS` (14) ngày (`slow_until`). *Chạy lại bình thường* bỏ giới hạn, nhật ký vẫn giữ.
- **Ngày sale** (`campaign.py`): ngày đôi và 25 hằng tháng; trong `AFF_SALE_LEAD_DAYS` (3) ngày trước đó kịch bản được dặn nhắc thêm giỏ chờ sale, cấm nói mức giảm.

Trang không có đăng nhập; POST từ trang web khác bị chặn (`same_origin_only`), và chỉ nên mở trong mạng nhà.

## Liên quan
- [cli](cli.md) · [review-and-post](../workflows/review-and-post.md) · [daily-run](../workflows/daily-run.md) · [shopee-api](shopee-api.md)
