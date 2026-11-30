---
title: CLI aff và API
summary: Lệnh aff (init-db, import-products, products, channel-add, channels, plan-day, import-links, muse-probe, muse-usage, serve) và các endpoint FastAPI đọc dữ liệu.
status: partial
sources: [backend/cli.py, backend/app/main.py, backend/core/config.py, pyproject.toml, .env.example]
updated: 2026-11-30
---

# CLI `aff` và API

Cài trên Windows: `python -m venv .venv`, `.venv\Scripts\activate`, `pip install -e ".[dev]"`. Cấu hình qua `.env` (tiền tố `AFF_`, mẫu ở `.env.example`).

## Việc mỗi ngày (khi chưa có Open API)

```bash
aff import-products san_pham.csv          # CSV xuất từ Shopee Affiliate hoặc tự gõ
aff plan-day                              # chọn SP cho từng kênh, tạo subid
#  -> output/<ngày>/links_to_convert_<ngày>.csv : tạo short link cho từng subid trên trang Shopee Affiliate
aff import-links short_links.csv          # file có cột subid + short link
#  -> output/<ngày>/links_<ngày>.csv : mọi link của ngày
aff make                                  # kịch bản → hình + giọng → ghép → hàng chờ
aff videos                                # xem trạng thái
```

## Lệnh

| Lệnh | Việc |
|---|---|
| `init-db` | Tạo DB SQLite (`data/affiliate.db`) |
| `import-products FILE` | Nhập/cập nhật sản phẩm, chấm điểm ([sourcing](sourcing.md)) |
| `products [--top N]` | Sản phẩm điểm cao nhất |
| `channel-add CODE PLATFORM [--niche] [--quota] [--disable]` | Thêm/sửa kênh |
| `channels` | Liệt kê kênh |
| `plan-day [--date]` | Lên kế hoạch ngày + xuất file link ([links](links.md)) |
| `import-links FILE [--date]` | Nhập short link |
| `make [--date] [--limit] [--video] [--workers] [--retry-failed]` | Làm video ([production](production.md)) |
| `videos [--date]` | Trạng thái video của ngày |
| `muse-probe --kind chat/image/video/speech --count N [--image]` | Đo quota Muse ([muse-client](muse-client.md)) |
| `muse-usage [--days]` | Thống kê lượt gọi Muse |
| `serve` | FastAPI ở `AFF_HOST:AFF_PORT` (mặc định 127.0.0.1:8100) |

## API (chỉ đọc, UI duyệt làm ở tuần 3)
`GET /health` · `GET /products?limit=` · `GET /channels` · `GET /days/{YYYY-MM-DD}/videos`

## Liên quan
- [overview](../architecture/overview.md) · [daily-run](../workflows/daily-run.md) · [tests](tests.md)
