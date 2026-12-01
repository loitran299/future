---
title: Quyết định kiến trúc
summary: D1–D12 đã chốt (30/11–1/12/2026) và lý do; đọc trước khi đề xuất đổi hướng.
updated: 2026-12-01
---

# Quyết định kiến trúc

| # | Quyết định | Lý do |
|---|---|---|
| D1 | Python 3.12 + FastAPI + SQLite (WAL), hàng đợi trong DB | Giống video-auto, 1 máy Windows, 1 người vận hành |
| D2 | Gọi muse-bridge qua HTTP, không sửa hay import repo đó | Tách biệt; muse-bridge đã có pool tài khoản, batch, job video |
| D3 | Chép mẫu từ video-auto (state machine, Protocol, cost ledger, wiki), không import | video-auto mới là khung, hai sản phẩm khác nhịp |
| D4 | Nhà cung cấp AI qua Protocol, chọn bằng cấu hình | Muse có thể bị khóa/đổi giao diện; đổi sang nhà cung cấp khác không sửa pipeline |
| D5 | Video dùng ảnh sản phẩm thật làm `first_frame`, chuyển động nhẹ, có bước chấm hình | Tránh AI làm sai sản phẩm |
| D6 | Đăng bài và comment bán tự động trong tháng 1; sau này chỉ dùng API chính thức | Bot đăng/comment là nguyên nhân khóa tài khoản lớn nhất |
| D7 | Mỗi video một subid `kenh_ngay_videoid` | Đối soát được hoa hồng theo video/kênh/ngành |
| D8 | Nguồn sản phẩm qua adapter: CSV trước, Open API khi có; không cào Shopee | Chưa có tài khoản affiliate (30/11) |
| D9 | Có giọng đọc; thử giọng Muse tiếng Việt trước, có TTS dự phòng | Loi chọn có giọng đọc |
| D10 | Quota Muse không là ràng buộc sản lượng; không có điều kiện đo quota | Loi (30/11): hết quota thì thêm tài khoản vào muse-bridge |
| D11 | Migration SQLite tối giản: `init_db` chỉ thêm cột mới có mặc định | Chưa cần Alembic; đổi cấu trúc lớn thì chuyển sang Alembic |
| D12 | Điểm sản phẩm = điểm dữ liệu + trọng số × hoa hồng thật; sản phẩm ra đơn được làm biến thể mới sau 3 ngày | Vòng phản hồi đơn giản, giải thích được; chưa đủ đơn để học theo ngành/mẫu (1/12) |

## Câu hỏi còn mở
- Giọng Muse tiếng Việt có đủ tốt không (tuần 2).
- Ngách cho 10 kênh đầu.

## Liên quan
- [overview](overview.md) · [risks](../risks.md) · [goals](../business/goals.md)
