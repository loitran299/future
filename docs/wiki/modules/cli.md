---
title: CLI aff và API
summary: Lệnh aff (init-db, import-products, products, channel-add, channels, plan-day, import-links, make, night, videos, import-commissions, report, muse-probe, muse-usage, serve), chạy đêm bằng Task Scheduler, và các endpoint FastAPI.
status: partial
sources: [backend/cli.py, backend/app/main.py, backend/core/config.py, pyproject.toml, .env.example, scripts/night.ps1]
updated: 2026-12-23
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
aff serve                                 # UI duyệt/đăng ở http://127.0.0.1:8100
```

## Chạy đêm (tuần 3)

`aff night [--date] [--workers N] [--no-plan]` (`backend/pipeline/night.py`): có Open API thì đối soát + săn sản phẩm trước → kiểm tra máy → plan-day (kèm short link) → đưa video có link vào hàng chờ → make → hàng chờ lần nữa → in tổng kết theo kênh (mỗi dòng có giờ). Video xong trước khi có short link nằm ở `composed`; sáng ra nhập link trên UI là vào hàng chờ.

Windows: `scripts/night.ps1` chạy `aff night` cho ngày đăng (chạy sau 12 giờ trưa thì là ngày mai), ghi `logs/night_<ngày>.log`. Đăng ký một lần:

```
schtasks /Create /SC DAILY /ST 23:30 /TN "aff-night" /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\Project\future\scripts\night.ps1"
```

Cần muse-bridge đang chạy và máy không ngủ trong đêm.

## Lệnh

| Lệnh | Việc |
|---|---|
| `init-db` | Tạo DB SQLite (`data/affiliate.db`) |
| `import-products FILE` | Nhập/cập nhật sản phẩm, chấm điểm ([sourcing](sourcing.md)) |
| `products [--top N]` | Sản phẩm điểm cao nhất |
| `channel-add CODE PLATFORM [--niche] [--keywords "dao, chảo"] [--quota] [--hours "11:30,19:00"] [--started-on YYYY-MM-DD] [--style classic/boxed/clean/pop/news] [--voice "..."] [--disable]` | Thêm/sửa kênh |
| `channels` | Liệt kê kênh |
| `violation-add CODE KIND [--note] [--pause N]` | Ghi vi phạm, kênh tự giảm nhịp ([ops-page](ops-page.md)) |
| `hunt` · `make-links [--date]` · `sync-commissions [--days]` | Shopee Open API ([shopee-api](shopee-api.md)) |
| `channel-kit CODE [--no-images]` | Bộ dựng kênh mới ([channel-setup](../workflows/channel-setup.md)) |
| `plan-day [--date]` | Lên kế hoạch ngày + xuất file link ([links](links.md)) |
| `import-links FILE [--date]` | Nhập short link, đưa video đã ghép vào hàng chờ |
| `make [--date] [--limit] [--video] [--workers] [--retry-failed]` | Làm video ([production](production.md)) |
| `night [--date] [--workers] [--no-plan]` | Chạy đêm: plan-day + make + hàng chờ |
| `videos [--date]` | Trạng thái video của ngày |
| `import-commissions FILE` | Nhập báo cáo đơn hàng, khớp subid, cập nhật điểm sản phẩm ([reconcile](../workflows/reconcile.md)) |
| `report [--days] [--by] [--top] [--telegram]` | Báo cáo hoa hồng; gửi Telegram nếu cấu hình |
| `muse-probe --kind chat/image/video/speech --count N [--image]` | Đo quota Muse ([muse-client](muse-client.md)) |
| `muse-usage [--days]` | Thống kê lượt gọi Muse |
| `doctor [--deep]` | Kiểm tra máy trước khi chạy ([ops](ops.md)) |
| `serve` | UI duyệt/đăng + API ở `AFF_HOST:AFF_PORT` (mặc định 127.0.0.1:8100) |

## API
Trang Vận hành: `GET /ops`, `/api/ops/...` ([ops-page](ops-page.md)). Đọc: `GET /health` · `GET /products?limit=` · `GET /channels` · `GET /days/{YYYY-MM-DD}/videos`. UI duyệt/đăng: `GET /` và `/api/...`, xem [review-and-post](../workflows/review-and-post.md). Báo cáo: `GET /report`, `GET /api/report?days=&by=`, `POST /api/commissions` (`{"csv": "..."}`), xem [reconcile](../workflows/reconcile.md).

## Liên quan
- [overview](../architecture/overview.md) · [daily-run](../workflows/daily-run.md) · [tests](tests.md)
