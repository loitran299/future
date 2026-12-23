# future

Hệ thống affiliate Shopee tự động: tìm sản phẩm hot, tạo link subid, làm video ngắn bằng Muse, xếp hàng chờ để người duyệt và đăng lên nhiều kênh, rồi đối soát hoa hồng.

## Dùng hằng ngày (không cần gõ lệnh)

Mở muse-bridge, chạy `aff serve`, rồi mở trình duyệt:

1. **http://127.0.0.1:8100/ops**: thêm kênh, nhập sản phẩm, bấm *Chạy trọn một ngày*.
2. **http://127.0.0.1:8100**: xem video, duyệt, tải về, đăng tay, bật nhãn AI, dán URL bài.
3. **http://127.0.0.1:8100/report**: xem hoa hồng theo kênh, sản phẩm, kiểu kịch bản.

## Cài đặt

Cần Python 3.12 và ffmpeg trong PATH.

```
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
aff doctor
```

Có tài khoản Shopee Affiliate được cấp Open API thì ghi `AFF_SHOPEE_APP_ID`, `AFF_SHOPEE_SECRET` vào `.env`: máy tự tìm sản phẩm, tạo short link và kéo hoa hồng. Chưa có thì dùng CSV.

Tài liệu chi tiết: [docs/wiki/index.md](docs/wiki/index.md).
