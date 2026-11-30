---
title: Shopee Affiliate
summary: Cách có hoa hồng, quy ước subid, Open API (cần tài khoản đã duyệt), phương án CSV khi chưa có API. Trạng thái 30/11 - chưa có tài khoản.
updated: 2026-11-30
---

# Shopee Affiliate

**Trạng thái (30/11/2026): chưa có tài khoản.** Việc đầu tiên của Loi là đăng ký chương trình Shopee Affiliate Việt Nam và chờ duyệt. Các chi tiết dưới đây là hiểu biết chung, cần đối chiếu trang chính thức khi có tài khoản.

## Cách ra tiền
- Người xem bấm link affiliate → mua trong thời gian ghi nhận → nhận hoa hồng theo % của ngành hàng/shop, có thể có mức trần mỗi đơn.
- Hoa hồng được xác nhận sau khi đơn hoàn tất; đơn huỷ/hoàn không tính.

## Quy ước subid
- Mỗi video một link, subid dạng `kenh_ngay_videoid` (ví dụ `bep01_20261205_v0123`).
- Link được lưu trong DB (bảng `affiliate_links`, xem [data-model](../architecture/data-model.md)) và xuất ra `output/YYYY-MM-DD/links_YYYY-MM-DD.csv`.

## Nguồn sản phẩm (adapter `ProductSource`)

| Nguồn | Khi nào | Ghi chú |
|---|---|---|
| CSV / dán link tay | Tuần 1–2, khi chưa có API | Cột tối thiểu: url, tên, giá, ảnh, % hoa hồng, đã bán |
| Shopee Affiliate Open API | Khi tài khoản được duyệt và cấp AppID/Secret | Tìm sản phẩm kèm % hoa hồng, tạo short link có subid |
| Cào trang Shopee | **Không làm** | Chống bot mạnh, vi phạm điều khoản |

## Tạo short link khi chưa có Open API
`aff plan-day` xuất `links_to_convert_<ngày>.csv`; tạo link rút gọn có subid cho từng dòng trên trang Shopee Affiliate, điền cột `short_link`, rồi `aff import-links`. Xem [links](../modules/links.md).

## Liên quan
- [reconcile](../workflows/reconcile.md) — dùng subid để đối soát
- [content-rules](content-rules.md) — điều cấm của chương trình
