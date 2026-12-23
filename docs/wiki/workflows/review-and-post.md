---
title: Duyệt và đăng mỗi sáng
summary: Vợ mở UI lưới (aff serve), duyệt/bỏ video có lý do, sao chép caption, tải video, đăng tay, dán URL bài, sao chép và ghim comment link; nhập short link ngay trên UI.
status: done
sources: [backend/review/service.py, backend/app/main.py, backend/app/static/review.html]
updated: 2026-12-23
---

# Duyệt và đăng mỗi sáng

Chạy `aff serve` rồi mở http://127.0.0.1:8100 trên máy chạy hệ thống.

0. Nếu còn video "đã ghép, chờ link": mở **Short link của ngày**, tải file subid, tạo short link trên trang Shopee Affiliate, chọn file CSV kết quả và bấm **Nhập short link**. Video đã ghép xong tự vào hàng chờ (`queue_ready`).
1. Mở UI, chọn ngày và kênh. Video xếp theo giờ nên đăng; mỗi thẻ ghi giờ, nền tảng, chỗ để link và việc gắn nhãn AI ([platforms](../modules/platforms.md)) (tab: chờ duyệt, đã duyệt, đã đăng, đã bỏ, đang làm/lỗi). Thấy lưới video của hôm nay cho kênh đó.
2. Xem nhanh, bấm **Duyệt** hoặc **Bỏ** (chọn lý do: sai sản phẩm, giọng lỗi, nhàm…). Lý do lưu ở `videos.reject_reason`, để sau này máy học. Video có dòng "⚠ Gần giống video v…" là na ná một video khác đã có ([ops](../modules/ops.md)); nên bỏ một trong hai.
3. Bấm **Sao chép caption**, **Tải video**, đăng tay lên nền tảng; Shopee Video thì gắn sản phẩm trực tiếp.
4. Tích **Đã bật nhãn AI khi đăng** (chưa tích thì không lưu được, `posts.ai_labeled`), dán URL bài vào UI, bấm **Lưu** → tạo dòng `posts`, video chuyển `posted`. Dán lại URL khác thì sửa URL, không tạo bài mới.
5. Bấm **Sao chép comment** (lời mời + link), dán dưới bài của mình, ghim, rồi tích **Đã ghim comment**.

## Quy tắc trạng thái (`backend/review/service.py`)

| Thao tác | Từ trạng thái | Sang |
|---|---|---|
| `approve` | queued, rejected | approved |
| `reject(reason)` (bắt buộc lý do) | queued, approved | rejected |
| `mark_posted(url, ai_labeled)` (http/https, lần đầu phải xác nhận nhãn AI) | queued, approved, posted | posted |
| `set_comment_pinned` | đã có `posts` | — |

API cho UI: `GET /api/review/{ngày}?channel=`, `POST /api/videos/{id}/approve|reject|posted|pinned`, `GET /api/videos/{id}/file/video.mp4|thumb.jpg[?download=1]` (chỉ 2 file này), `GET /api/days/{ngày}/links-to-convert`, `POST /api/days/{ngày}/links` (`{"csv": "..."}`).

Dùng UI trên điện thoại cùng wifi: đặt `AFF_HOST=0.0.0.0` rồi mở `http://<IP máy>:8100`. UI không có đăng nhập, nên chỉ làm vậy trong mạng nhà; nút sao chép có thể cần bấm giữ để chép tay vì trình duyệt chặn clipboard ngoài localhost.

Theo [content-rules](../business/content-rules.md): không comment bài người khác, không dùng bot đăng.

## Liên quan
- [daily-run](daily-run.md) · [channels](../business/channels.md) · [reconcile](reconcile.md)
