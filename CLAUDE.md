# CLAUDE.md

Hệ thống affiliate Shopee tự động: săn sản phẩm hot → tạo link subid → làm video ngắn bằng Muse (qua `muse-bridge`) → hàng chờ để người duyệt và đăng lên nhiều kênh → đối soát hoa hồng theo subid. Người vận hành: vợ của Loi. Stack đã chốt: Python 3.12 + FastAPI + SQLite. **Hiện mới có wiki, chưa có code.**

## Đọc ngữ cảnh (tiết kiệm token)

1. Đọc `docs/wiki/index.md` trước (mục lục 1 dòng/trang).
2. Chỉ mở trang liên quan đến việc đang làm; mỗi trang có `summary` và `sources` ở đầu.
3. Trước khi đổi hướng kiến trúc, đọc `docs/wiki/architecture/decisions.md`.

## Lệnh

```bash
pytest tests/test_wiki_links.py   # kiểm tra link wiki và trang mồ côi
```

## Repo liên quan

- `loitran299/muse-bridge`: API kiểu OpenAI tại `http://localhost:3939/v1` (chat, ảnh, video, giọng, batch). `future` chỉ gọi HTTP, không sửa repo đó.
- `loitran299/video-auto`: tham khảo mẫu (state machine theo bước, provider Protocol, cost ledger, wiki). Chép mẫu, không import.

## Quy tắc bắt buộc

- **Đăng bài và comment là bán tự động**: máy soạn sẵn, người bấm gửi. Không viết bot giả lập bấm để đăng/comment, không comment vào bài của người khác, không cào trang Shopee. Xem `docs/wiki/business/content-rules.md`.
- **Mỗi video một subid riêng** dạng `kenh_ngay_videoid`, để đối soát được.
- **Không đăng trùng một file video lên nhiều kênh**: mỗi kênh nhận biến thể riêng.
- Gọi Muse qua adapter theo Protocol, không hard-code tên model; đếm lượt gọi để theo dõi quota.
- Cookie, API key, AppID/Secret Shopee không nằm trong code hay `.env` commit lên git. Không commit `data/`, `output/`, `*.db`.
- Docstring, comment, thông báo viết tiếng Việt; tên định danh tiếng Anh.

## Giữ wiki đúng với code

Khi đổi code: sửa các trang wiki có file đó trong `sources`, cập nhật `status`/`updated`, thêm 1 dòng vào `docs/wiki/log.md`. Trang mới phải có trong `docs/wiki/index.md`. Chi tiết: `docs/wiki/maintenance.md`.
