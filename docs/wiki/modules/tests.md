---
title: Test
summary: pytest - nhập CSV/chấm điểm, planner + subid + file link, MuseClient với transport giả, đo quota, sản xuất video, duyệt/đăng, chạy đêm, đối soát, CLI đầu-cuối, API, link wiki.
status: done
sources: [tests/test_shopee_api.py, tests/test_ops_page.py, tests/test_production.py, tests/conftest.py, tests/test_sourcing.py, tests/test_links.py, tests/test_muse.py, tests/test_cli.py, tests/test_review.py, tests/test_reconcile.py, tests/test_platforms.py, tests/test_styles.py, tests/test_multi.py, tests/test_channel_kit.py, tests/test_ops.py, tests/test_hooks.py, tests/test_dedup.py, tests/test_wiki_links.py]
updated: 2026-12-23
---

# Test

`pytest` chạy toàn bộ (không cần muse-bridge thật: dùng `httpx.MockTransport`). DB test là SQLite trong RAM (`conftest.py`).

| File | Kiểm tra |
|---|---|
| `test_sourcing.py` | parse số/hoa hồng/link, CSV tiếng Việt, chấm điểm, upsert |
| `test_links.py` | subid, quy tắc plan_day (ngách, không lặp, 14 ngày), xuất/nhập link |
| `test_muse.py` | chat JSON, ghi lỗi, job video, công thức đo quota, probe với bridge giả |
| `test_production.py` | parse kịch bản, xoay mẫu, chia đoạn + ASS, chạy cả luồng với Muse giả và ffmpeg thật, retry → failed, migration thêm cột |
| `test_review.py` | `queue_ready` cần short link, quy tắc duyệt/bỏ/đăng/ghim, chỉ phục vụ video.mp4/thumb.jpg, API UI + nhập link, `aff night` khi Muse lỗi |
| `test_reconcile.py` | parse tiền/trạng thái, nhập báo cáo (subid gộp, đơn nhiều sản phẩm, huỷ, nhập lại), báo cáo theo nhóm, điểm phản hồi, planner ưu tiên sản phẩm ra đơn, Telegram giả, API + CLI |
| `test_platforms.py` | cắt caption/hashtag, parse giờ, rải giờ đăng, prompt + CTA theo nền tảng, hàng chờ gán giờ |
| `test_styles.py` | phụ đề từng từ (cắt cụm, karaoke), chọn phong cách theo kênh, phụ đề/tiêu đề hook theo phong cách, đủ 10 mẫu, ghép video ảnh lia |
| `test_multi.py` | planner gộp sản phẩm cùng ngành (hoặc rơi về video thường), file link nhiều dòng chung subid, nhập theo product_url, hàng chờ cần đủ link, prompt/ảnh/giá |
| `test_channel_kit.py` | bộ dựng kênh: prompt theo nền tảng, cắt bio, ảnh lỗi bỏ qua, kit.md |
| `test_ops.py` | doctor (DB, đĩa, muse giả, --deep), QC video (đúng/sai khung/im lặng/không tiếng), chạy đêm báo Telegram khi máy chưa sẵn sàng |
| `test_hooks.py` | xoay kiểu hook, prompt nhiều hook, chấm chọn hook (kể cả chấm lỗi), lưu kiểu hook |
| `test_dedup.py` | khoảng cách dHash, hai video cùng hình khác độ phân giải bị nhận là gần giống, bỏ qua video đã bị bỏ |
| `test_shopee_api.py` | Open API giả: chữ ký, giới hạn tốc độ, săn theo từ khoá, short link 3 sub id, kéo hoa hồng, chạy đêm trọn luồng và khi API hỏng |
| `test_ops_page.py` | kênh/vi phạm, ngày sale, khóa chạy, dừng giữa chừng, việc nền, sau thuế, nhạc theo tâm trạng + ducking, API `/api/ops` |
| `test_cli.py` | luồng CLI import → channel → plan → import-links; API `/health` |
| `test_wiki_links.py` | link wiki không gãy, trang nào cũng có trong index và có summary |

## Liên quan
- [cli](cli.md) · [maintenance](../maintenance.md)
