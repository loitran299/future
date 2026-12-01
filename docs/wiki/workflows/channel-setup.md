---
title: Dựng kênh mới
summary: aff channel-add rồi aff channel-kit - Muse gợi ý tên, tên người dùng, bio, giới thiệu, ý tưởng video đầu, ảnh đại diện/ảnh bìa, kèm checklist nuôi kênh 14 ngày theo TikTok/Facebook; người tự tạo tài khoản.
status: done
sources: [backend/channels/kit.py, backend/cli.py]
updated: 2026-12-01
---

# Dựng kênh mới

1. `aff channel-add bep01 tiktok --niche "bếp" --voice "giọng nữ miền Nam, vui"` (mặc định 2 bài/ngày).
2. `aff channel-kit bep01` (cần muse-bridge; `--no-images` để bỏ ảnh). Kết quả ở `output/channels/bep01/`: `kit.md`, `kit.json`, `avatar.png`, `cover.png`.
3. Người tự tạo tài khoản trên nền tảng, chọn tên/tên người dùng trong `kit.md`, điền bio, ảnh.
4. Ngày bắt đầu đăng: `aff channel-add bep01 tiktok --started-on YYYY-MM-DD`. 14 ngày đầu máy chỉ làm 1 video/ngày ([platforms](../modules/platforms.md)).
5. Làm theo checklist "Nuôi kênh 14 ngày" trong `kit.md`.

## Nội dung bộ dựng kênh (`make_kit`)
- Muse (chat JSON): 5 tên kênh, 5 tên người dùng (bỏ khoảng trắng, chữ thường), bio cắt theo giới hạn nền tảng (`BIO_MAX`: TikTok 80, Facebook 255…), có ghi là kênh dùng link tiếp thị liên kết, đoạn giới thiệu, 3 ý tưởng video đầu, mô tả ảnh đại diện và ảnh bìa (không chữ, không logo, không người thật).
- Ảnh: Muse tạo ảnh vuông 1024 (đại diện) và ngang 1792x1024 (bìa); lỗi thì vẫn có mô tả để tự làm.
- Checklist nuôi kênh (`WARMUP`) cho `tiktok` và `facebook` (nền tảng chính, Loi chốt 01/12), mặc định ngắn cho nền tảng khác. Theo [platform-rules](../research/platform-rules.md): TikTok chỉ đặt link Shopee ở bio khi là tài khoản doanh nghiệp > 1.000 follower; Facebook link ở bình luận đầu.

Không tự động tạo tài khoản, không dùng nhiều tài khoản để đẩy nhau ([content-rules](../business/content-rules.md)).

## Liên quan
- [channels](../business/channels.md) · [platforms](../modules/platforms.md) · [cli](../modules/cli.md)
