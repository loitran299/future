---
title: Wiki future — mục lục
summary: Điểm vào của wiki. Mỗi trang 1 dòng; đọc trang này rồi chỉ mở trang cần.
updated: 2026-12-23
---

# Wiki future

Wiki tri thức của repo theo kiểu **LLM-wiki** (mỗi trang một chủ đề, link tương đối nối các trang, `index.md` là mục lục, `log.md` là nhật ký). Cách cập nhật: [maintenance](maintenance.md).

Trạng thái: `done` đã có code · `partial` có khung · `planned` mới là kế hoạch. Đã có code: săn sản phẩm (CSV), subid/link, client muse-bridge, sản xuất video (kịch bản → hình + giọng → ghép → hàng chờ), chạy đêm (`aff night`), UI duyệt/đăng, đối soát hoa hồng + báo cáo + Telegram, trang Vận hành, Shopee Open API (chưa thử với tài khoản thật). Chưa có: đăng nháp qua API chính thức của nền tảng.

## Nghiệp vụ
- [goals](business/goals.md) — mục tiêu, KPI, ai làm gì, quyết định đã chốt ngày 30/11.
- [shopee-affiliate](business/shopee-affiliate.md) — hoa hồng, subid, Open API, việc cần đăng ký.
- [channels](business/channels.md) — chiến lược nhiều kênh, ngách, số bài mỗi kênh.
- [content-rules](business/content-rules.md) — điều được và không được làm khi đăng, comment, tạo nội dung.

## Kiến trúc
- [overview](architecture/overview.md) — sơ đồ khối, module, luồng dữ liệu. `partial`
- [decisions](architecture/decisions.md) — quyết định D1–D12 và lý do.
- [data-model](architecture/data-model.md) — các bảng SQLite và thư mục output. `partial`
- [muse-bridge](architecture/muse-bridge.md) — cách gọi muse-bridge, quota, giới hạn.

## Module code
- [cli](modules/cli.md) — lệnh `aff`, chạy đêm bằng Task Scheduler, API; việc mỗi ngày khi chưa có Open API. `partial`
- [sourcing](modules/sourcing.md) — nhập CSV sản phẩm, chấm điểm. `partial`
- [shopee-api](modules/shopee-api.md) — Open API: săn sản phẩm, short link, kéo hoa hồng. `partial`
- [ops-page](modules/ops-page.md) — trang `/ops`: chạy việc, sửa kênh, vi phạm, ngày sale. `done`
- [links](modules/links.md) — plan_day, subid, xuất/nhập file link. `partial`
- [platforms](modules/platforms.md) — caption/hashtag/CTA/giờ vàng/nhãn AI theo nền tảng, rải giờ đăng. `done`
- [production](modules/production.md) — kịch bản, hình + giọng, ghép FFmpeg, runner, `aff make`. `partial`
- [muse-client](modules/muse-client.md) — MuseClient, ghi muse_usage, đo quota. `partial`
- [ops](modules/ops.md) — `aff doctor`, kiểm tra video sau khi ghép, báo Telegram khi chạy đêm. `done`
- [tests](modules/tests.md) — test hiện có. `done`

## Luồng việc
- [daily-run](workflows/daily-run.md) — luồng chạy đêm 6 bước của máy (đã có code cả 6 bước). `partial`
- [channel-setup](workflows/channel-setup.md) — dựng kênh mới: tên, bio, ảnh, checklist nuôi 14 ngày (`aff channel-kit`). `done`
- [review-and-post](workflows/review-and-post.md) — UI duyệt/đăng mỗi sáng: duyệt, bỏ có lý do, tải video, dán URL bài, ghim comment. `done`
- [reconcile](workflows/reconcile.md) — nhập báo cáo đơn hàng, khớp subid, báo cáo theo kênh/mẫu/ngành, điểm phản hồi, Telegram. `done`

## Nghiên cứu
- [improvements](research/improvements.md) — 13 đề xuất cải tiến xếp theo tác động (01/12/2026), mục nào đã làm, điểm mâu thuẫn nhịp đăng cần chốt. `partial`
- [open-source-repos](research/open-source-repos.md) — repo mã nguồn mở tham khảo: video ngắn, phụ đề từng từ, template, lịch đăng, hàng đợi.
- [platform-rules](research/platform-rules.md) — quy định Shopee/TikTok/YouTube/Meta, luật VN 2025–2026, kinh nghiệm cộng đồng.

## Khác
- [roadmap](roadmap.md) — lộ trình 4 tuần (1–28/12/2026) và điều kiện qua mỗi tuần.
- [risks](risks.md) — rủi ro khóa tài khoản, quota, chất lượng và cách giảm.
- [glossary](glossary.md) — subid, hook, CTA, I2V, quota…
- [log](log.md) — nhật ký thay đổi của wiki.
