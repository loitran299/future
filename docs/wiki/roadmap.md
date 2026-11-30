---
title: Lộ trình 4 tuần
summary: Tuần 1 nền móng + đo quota Muse, tuần 2 video đầu tiên, tuần 3 sản xuất hàng loạt 50/ngày, tuần 4 đối soát + 100/ngày. Mỗi tuần có điều kiện qua.
status: planned
updated: 2026-11-30
---

# Lộ trình 4 tuần

Giả sử bắt đầu thứ Hai 1/12/2026. Không tăng sản lượng khi chưa đạt điều kiện của tuần trước.

| Tuần | Tên | Việc chính | Điều kiện qua |
|---|---|---|---|
| 1 (1–7/12) | Nền móng + đo | Wiki + CLAUDE.md; khung DB + worker; nhập sản phẩm bằng CSV/dán link; tạo link subid; **đo quota Muse 1 tài khoản** | Biết mỗi tài khoản Muse làm được bao nhiêu clip/tuần |
| 2 (8–14/12) | Video đầu tiên | Kịch bản qua Muse; clip từ ảnh thật; giọng Muse tiếng Việt (thử) + ghép FFmpeg; 10 video/ngày | Vợ duyệt được ≥ 7/10 video |
| 3 (15–21/12) | Sản xuất hàng loạt | Chạy đêm theo lô (batch); UI duyệt + đăng; 50 video/ngày; 3–5 kênh đầu | 50 video/đêm không lỗi |
| 4 (22–28/12) | Đo tiền + tăng tốc | Đối soát theo subid; chấm điểm theo đơn; 100 video/ngày; báo cáo Telegram; 10 kênh | Có báo cáo hoa hồng theo từng video |

- 12.12 rơi vào tuần 2: dùng các video thử đầu tiên cho đợt sale này.
- Nếu tuần 1 cho thấy quota không đủ, tuần 3–4 chuyển sang video lai (ít clip AI, nhiều ảnh thật có zoom/pan).
- Open API Shopee chỉ xin được sau khi tài khoản affiliate được duyệt; tới lúc đó `sourcing` dùng CSV.
- Sau tháng 1: lên 20 kênh, Muse 20–30 tài khoản, cân nhắc đăng tự động qua API chính thức (xem [decisions](architecture/decisions.md) D6).

## Liên quan
- [goals](business/goals.md) — KPI mà lộ trình nhắm tới
- [risks](risks.md) — lý do có điều kiện qua mỗi tuần
