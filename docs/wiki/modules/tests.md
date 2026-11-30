---
title: Test
summary: pytest - nhập CSV/chấm điểm, planner + subid + file link, MuseClient với transport giả, đo quota, CLI đầu-cuối, API, link wiki.
status: done
sources: [tests/conftest.py, tests/test_sourcing.py, tests/test_links.py, tests/test_muse.py, tests/test_cli.py, tests/test_wiki_links.py]
updated: 2026-11-30
---

# Test

`pytest` chạy toàn bộ (không cần muse-bridge thật: dùng `httpx.MockTransport`). DB test là SQLite trong RAM (`conftest.py`).

| File | Kiểm tra |
|---|---|
| `test_sourcing.py` | parse số/hoa hồng/link, CSV tiếng Việt, chấm điểm, upsert |
| `test_links.py` | subid, quy tắc plan_day (ngách, không lặp, 14 ngày), xuất/nhập link |
| `test_muse.py` | chat JSON, ghi lỗi, job video, công thức đo quota, probe với bridge giả |
| `test_cli.py` | luồng CLI import → channel → plan → import-links; API `/health` |
| `test_wiki_links.py` | link wiki không gãy, trang nào cũng có trong index và có summary |

## Liên quan
- [cli](cli.md) · [maintenance](../maintenance.md)
