---
title: Module links và planner
summary: plan_day chọn sản phẩm cho từng kênh (đúng ngách, không lặp trong ngày, không dùng lại trong 14 ngày, sản phẩm đã ra đơn thì 3 ngày), tạo subid; xuất file cần tạo short link, nhập lại short link, xuất links_<ngày>.csv.
status: partial
sources: [backend/links/auto.py, backend/pipeline/planner.py, backend/links/subid.py, backend/links/files.py]
updated: 2026-12-23
---

# Module links và planner

## `plan_day(session, run_date, settings)`
- Mỗi kênh đang bật nhận tới `daily_quota` video; chạy lại trong ngày chỉ bù phần thiếu.
- Kênh có `niche` chỉ nhận sản phẩm có `category` chứa niche (không phân biệt hoa thường).
- Một sản phẩm chỉ cho một kênh mỗi ngày; không dùng lại trong `AFF_REUSE_AFTER_DAYS` (14) ngày; sản phẩm đã ra đơn (`products.orders > 0`) được làm lại sau `AFF_WINNER_REUSE_DAYS` (3) ngày. Cứ video thứ `AFF_MULTI_EVERY` (4) của kênh (đếm mọi ngày) là video nhiều sản phẩm: thêm `AFF_MULTI_COUNT - 1` sản phẩm cùng ngành (so `category`, đủ điều kiện như trên), không đủ thì làm video thường. File link: mỗi món một dòng, chung subid; khi nhập, cột `product_url` chỉ ra món nào (link món chính vào `affiliate_links`, món thêm vào `video_item.short_link`). Số bài mỗi kênh = `effective_quota`: kênh còn trong thời gian nuôi chỉ được `AFF_WARMUP_QUOTA` bài/ngày ([platforms](platforms.md)) ([reconcile](../workflows/reconcile.md)).
- Trả `DayPlan` (số video mới theo kênh, số còn thiếu vì hết sản phẩm phù hợp).

## subid
`make_subid("bep01", 2026-12-01, 42)` → `bep01_20261201_v42`; mã kênh 2–16 chữ thường/số. `parse_subid` làm ngược lại (dùng khi đối soát). Shopee không nhận `_` trong ô Sub_id nên `sub_ids()` tách thành 3 ô; `normalize_subid()` ghép lại từ dạng nối `_`, `-` hoặc nhiều cột. Có Open API thì link tạo tự động ([shopee-api](shopee-api.md)).

## File (thư mục `output/<ngày>/`)
| File | Khi nào | Cột |
|---|---|---|
| `links_to_convert_<ngày>.csv` | sau `plan-day`, chỉ link chưa có short link | subid, product_url, product_name, channel, sub_id1–3, short_link (trống) |
| `links_<ngày>.csv` | sau `plan-day` và `import-links` | channel, platform, video_id, subid, product_name, price_vnd, product_url, short_link |

`import_short_links` nhận cột subid (`subid`, hoặc `Sub_id1`…`Sub_id5`) và cột link (`short_link`, `Link`, `Affiliate link`, `Link rút gọn`…); video chuyển `planned` → `link_ready`.

## Liên quan
- [shopee-affiliate](../business/shopee-affiliate.md) · [daily-run](../workflows/daily-run.md) · [reconcile](../workflows/reconcile.md)
