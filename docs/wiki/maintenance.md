---
title: Cách giữ wiki cập nhật
summary: Quy ước trang (frontmatter, link tương đối), khi đổi code sửa trang nào, checklist sau mỗi thay đổi.
updated: 2026-11-30
---

# Cách giữ wiki cập nhật

Wiki theo mẫu LLM-wiki của repo video-auto: mục lục (`index.md`) + các trang nhỏ, nối nhau bằng link tương đối. Claude đọc mục lục rồi chỉ mở trang cần.

## Quy ước một trang

```markdown
---
title: Tên trang
summary: 1–2 câu, đủ để quyết định có cần mở trang không.
status: done | partial | planned      # trang về code hoặc luồng việc
sources: [future/sourcing/x.py]       # file code mà trang mô tả
updated: YYYY-MM-DD
---
# Tiêu đề
Nội dung ngắn: sự thật, bảng, chữ ký hàm. Không chép nguyên code.
## Liên quan
- [trang](../path.md) — vì sao liên quan
```

- Link luôn là đường dẫn tương đối tới file `.md` có thật (`tests/test_wiki_links.py` kiểm tra).
- Mỗi trang có `summary` và có mặt trong [index](index.md).
- Viết tiếng Việt; tên hàm, bảng, biến để nguyên tiếng Anh.

## Khi đổi code

1. Tìm trang có file đó trong `sources`: `grep -rl "<đường dẫn file>" docs/wiki`.
2. Sửa nội dung, `status`, `updated`.
3. Module mới chưa có trang → tạo `modules/<tên>.md`, thêm vào [index](index.md), thêm link ở trang lân cận.
4. Quyết định kiến trúc mới → thêm mục `Dn` vào [decisions](architecture/decisions.md).
5. Thêm 1 dòng vào [log](log.md).
6. Chạy `pytest tests/test_wiki_links.py`.

Quy tắc ngắn và bắt buộc để ở `CLAUDE.md`; chi tiết để ở wiki.

## Liên quan
- [index](index.md) · [log](log.md)
