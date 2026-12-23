---
title: Module sourcing
summary: Đọc CSV sản phẩm (tên cột tiếng Việt/Anh linh hoạt), chuẩn hóa link Shopee, chấm điểm theo hoa hồng × độ bán chạy × rating, upsert vào bảng products.
status: partial
sources: [backend/sourcing/csv_source.py, backend/sourcing/scoring.py]
updated: 2026-12-23
---

# Module sourcing

- `ProductSource` (Protocol, `fetch() -> list[ProductRow]`): mọi nguồn sản phẩm. Có `CsvProductSource` và `ShopeeApiSource` ([shopee-api](shopee-api.md)) cùng interface (D8).
- CSV: dấu phân cách `,` `;` hoặc tab; cột bắt buộc: link + tên. Tên cột nhận cả tiếng Việt có dấu (`Tên sản phẩm`, `Giá`, `Tỷ lệ hoa hồng`, `Đã bán`, `Đánh giá`, `Ngành hàng`, `Ảnh`) và tiếng Anh, xem `COLUMN_ALIASES`.
- Cột ảnh: nhiều ảnh cách nhau bởi `|` `;` hoặc khoảng trắng; mỗi ảnh là link http(s) hoặc đường dẫn tuyệt đối tới file trên máy (không có dấu cách, file phải tồn tại), dùng khi tự lưu ảnh sản phẩm.
- Số: `899.000₫` → 899000, `12,3k` → 12300, `5k+` → 5000, `2tr` → 2.000.000; hoa hồng `8%`, `0.08` hoặc `8` đều là 8%.
- Link: `...-i.<shop>.<item>` hoặc `/product/<shop>/<item>` → `https://shopee.vn/product/<shop>/<item>` (chống trùng).
- `score_product` = (giá × % hoa hồng / 1000) × (1 + log10(đã bán + 1)) × (rating/5, chưa có rating thì 0,8); giá ngoài `AFF_MIN_PRICE_VND`–`AFF_MAX_PRICE_VND` → 0 (bị bỏ). Điểm cuối cùng `product_score` = `score_product` + `AFF_FEEDBACK_WEIGHT` × `commission_earned_vnd`/1000 (từ đối soát, xem [reconcile](../workflows/reconcile.md)).
- `upsert_products` cập nhật theo link chuẩn, giữ giá trị cũ khi dòng mới để trống.

## Liên quan
- [shopee-affiliate](../business/shopee-affiliate.md) · [data-model](../architecture/data-model.md) · [links](links.md)
