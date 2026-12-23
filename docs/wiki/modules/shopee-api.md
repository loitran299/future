---
title: Shopee Affiliate Open API
summary: Client GraphQL chính thức (ký SHA256, chờ khi bị giới hạn), săn sản phẩm theo từ khoá kênh, tạo short link 3 sub id, kéo hoa hồng; bật bằng AFF_SHOPEE_APP_ID/SECRET. Chưa chạy với tài khoản thật.
status: partial
sources: [backend/shopee/client.py, backend/sourcing/openapi_source.py, backend/links/auto.py, backend/reconcile/sync.py]
updated: 2026-12-23
---

# Shopee Affiliate Open API

Bật: ghi `AFF_SHOPEE_APP_ID`, `AFF_SHOPEE_SECRET` vào `.env` trên máy (không commit). Trống thì mọi thứ vẫn chạy bằng CSV. **Mới thử với máy chủ giả**; lần đầu có khoá thật thì chạy `aff hunt` rồi xem kết quả.

| Việc | Lệnh | Hàm |
|---|---|---|
| Săn sản phẩm hot | `aff hunt` | `hunt_products` |
| Tạo short link cho video của ngày | `aff make-links [--date]` | `create_short_links` |
| Kéo đơn hàng, hoa hồng | `aff sync-commissions [--days 60]` | `sync_commissions` |

`aff night` và trang [Vận hành](ops-page.md) tự làm cả ba. Lỗi Shopee không dừng đêm sản xuất: ghi nhật ký, báo Telegram, làm tiếp với dữ liệu đang có.

## Chi tiết
- `POST https://open-api.affiliate.shopee.vn/graphql`, header `Authorization: SHA256 Credential=<AppId>, Timestamp=<giây>, Signature=SHA256(AppId+Timestamp+Payload+Secret)`; không phải HMAC, payload là đúng chuỗi JSON gửi đi.
- Lỗi 10030 (giới hạn tốc độ): chờ 5, 10, 20 giây rồi thử lại. 10020: sai chữ ký/khoá. 10035: chưa được cấp quyền API.
- **Săn sản phẩm** (`productOfferV2`): mỗi từ khoá của kênh (`channels.keywords`, trống thì `niche`) lấy `AFF_HUNT_PAGES` trang bán chạy và hoa hồng cao; giữ hàng trong khoảng giá, bán ≥ `AFF_HUNT_MIN_SOLD`, rating ≥ `AFF_HUNT_MIN_RATING`, có ảnh. API không trả tên ngành nên `category` = ngách của kênh. Không ghi đè ngành và ảnh đã nhập từ CSV. API chỉ có 1 ảnh mỗi sản phẩm.
- **Sub id**: mỗi ô chỉ nhận chữ và số (không có `_`), tối đa 5 ô, nên subid `bep01_20261201_v42` gửi thành `bep01`, `20261201`, `v42`. Báo cáo trả `utmContent` = `bep01-20261201-v42--`, `normalize_subid` đưa về dạng trong DB.
- **Hoa hồng** (`conversionReport`): tối đa 90 ngày, phân trang bằng `scrollId` (sống 30 giây, dùng một lần). Dòng `FRAUD`, `CANCELLED`, `UNPAID` không tính tiền. Khoá đơn giống CSV nên nhập cả hai nguồn không bị trùng.

Nguồn (cộng đồng, 12/2026): [bcat95/shopee-aff](https://github.com/bcat95/shopee-aff), [Shopee.Affiliate NuGet](https://www.nuget.org/packages/Shopee.Affiliate), [quy tắc sub id](https://github.com/fernandolisboa/mascate/pull/109).

## Liên quan
- [shopee-affiliate](../business/shopee-affiliate.md) · [sourcing](sourcing.md) · [links](links.md) · [reconcile](../workflows/reconcile.md)
