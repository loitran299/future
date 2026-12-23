---
title: Đối soát hoa hồng
summary: Nhập báo cáo đơn hàng Shopee (CLI hoặc trang /report), khớp subid về video/kênh, báo cáo theo kênh/mẫu/ngành/sản phẩm/video, cộng điểm cho sản phẩm ra đơn, gửi tóm tắt Telegram.
status: done
sources: [backend/reconcile/importer.py, backend/reconcile/report.py, backend/reconcile/notify.py, backend/app/static/report.html, backend/sourcing/scoring.py]
updated: 2026-12-23
---

# Đối soát hoa hồng

Làm hằng tuần (hoặc hằng ngày khi có đơn):

1. Tải báo cáo đơn hàng (CSV) trên trang Shopee Affiliate. Có Open API thì bỏ qua bước 1–2: `aff night` tự kéo, hoặc `aff sync-commissions` ([shopee-api](../modules/shopee-api.md)).
2. Nhập: `aff import-commissions <file>` hoặc trang **Báo cáo hoa hồng** (`aff serve`, mở `/report`, mục "Nhập báo cáo đơn hàng").
3. Xem: `aff report [--days 30] [--by channel|template|hook|category|product|video]` hoặc trên trang `/report`.
4. Gửi tóm tắt: `aff report --telegram` (cần `AFF_TELEGRAM_BOT_TOKEN`, `AFF_TELEGRAM_CHAT_ID` trong `.env` trên máy).

## Nhập (`import_commissions`)
- Mỗi dòng CSV là một sản phẩm trong đơn; khoá `(order_id, item_key)` với `item_key` = item id + model id. Nhập lại báo cáo mới hơn chỉ cập nhật trạng thái và tiền, không tính trùng.
- Cột tìm theo bí danh (`ALIASES`): mã đơn, trạng thái, item id, model id, tên, giá, số lượng, giá trị đơn, hoa hồng, thời gian đặt. Hoa hồng ưu tiên "Hoa hồng ròng tiếp thị liên kết", rồi hoa hồng của dòng sản phẩm, cuối cùng mới tới cả đơn. Bắt buộc: mã đơn, hoa hồng, ít nhất một cột `Sub_id...`.
- Subid `kenh_ngay_vID` được tìm trong mọi cột Sub_id, kể cả khi bị gộp với chữ khác bằng dấu "-". Khớp với `affiliate_links` → gắn `video_id`, `channel_code`. Subid đúng dạng nhưng không có trong DB được báo lại.
- Trạng thái: chữ có "huỷ/cancel/chưa thanh toán/hoàn tiền/trả hàng" → `cancelled` (không tính tiền); "hoàn thành/completed/đã xác nhận" → `completed`; còn lại `pending`.
- Giờ trong báo cáo hiểu là giờ Việt Nam (UTC+7).
- **Chưa có file thật để đối chiếu** (30/11 chưa có tài khoản). Khi có, thử nhập một file; báo lỗi thiếu cột thì thêm tên cột vào `ALIASES`.

## Báo cáo (`totals`, `breakdown`, `text_report`)
- Tổng: hoa hồng không tính đơn huỷ, ước tính sau thuế (`AFF_TAX_RATE` 10%), đã xác nhận, đang chờ, số đơn, đơn huỷ, phần không khớp subid.
- Theo nhóm: hoa hồng, đã xác nhận, số đơn, số video đã đăng (`posted`, theo `run_date` trong khoảng), hoa hồng trung bình mỗi video đăng. Nhóm `video` chỉ liệt kê video có đơn.
- Lọc theo ngày đặt hàng (`--days`, 0 = tất cả).

## Vòng phản hồi
- `apply_feedback` (chạy sau mỗi lần nhập): ghi `products.orders`, `products.commission_earned_vnd`, tính lại `score` = điểm dữ liệu + `AFF_FEEDBACK_WEIGHT` × hoa hồng thật (nghìn đồng). Sản phẩm bị loại vì giá vẫn là 0 điểm.
- Planner cho sản phẩm đã ra đơn làm video mới sau `AFF_WINNER_REUSE_DAYS` (mặc định 3) thay vì 14 ngày; video mới là biến thể khác (kênh/mẫu khác), không đăng lại file cũ.
- Chưa làm: cộng điểm theo ngành hoặc ưu tiên mẫu kịch bản ra tiền trong `pick_template`; xem bảng `--by template`/`--by category` để quyết định khi đã có đủ đơn.

## Liên quan
- [shopee-affiliate](../business/shopee-affiliate.md) · [data-model](../architecture/data-model.md) · [goals](../business/goals.md) · [sourcing](../modules/sourcing.md) · [links](../modules/links.md)
