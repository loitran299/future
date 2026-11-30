---
title: Đối soát hoa hồng
summary: Hằng tuần nhập báo cáo đơn/hoa hồng Shopee, khớp theo subid, ra bảng theo kênh/mẫu/ngành, đưa điểm về bước săn sản phẩm.
status: planned
sources: []
updated: 2026-11-30
---

# Đối soát hoa hồng

1. Tải báo cáo đơn/hoa hồng từ trang Shopee Affiliate (hoặc Open API khi có).
2. Nhập vào bảng `commissions`; tách subid thành kênh, ngày, video.
3. Báo cáo: hoa hồng theo kênh, theo mẫu kịch bản, theo ngành, theo sản phẩm; video nào có đơn.
4. Đưa điểm về `sourcing` (ưu tiên ngành/mẫu ra tiền) và gợi ý làm biến thể cho video có đơn.
5. Gửi tóm tắt qua Telegram (tuần 4).

## Liên quan
- [shopee-affiliate](../business/shopee-affiliate.md) · [data-model](../architecture/data-model.md) · [goals](../business/goals.md)
