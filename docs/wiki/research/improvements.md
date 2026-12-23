---
title: Đề xuất cải tiến (nghiên cứu 01/12/2026)
summary: 13 đề xuất cải tiến xếp theo tác động, tổng hợp từ repo mã nguồn mở và quy định/kinh nghiệm nền tảng; gồm 2 điểm mâu thuẫn với kế hoạch hiện tại cần Loi chốt.
status: partial
updated: 2026-12-23
---

# Đề xuất cải tiến

Tổng hợp từ [open-source-repos](open-source-repos.md) và [platform-rules](platform-rules.md). Mỗi mục ghi: vì sao, làm gì trong `future`, công sức (thấp/vừa/cao).

## Đã làm (cùng ngày, sau khi nghiên cứu)
Đã có code ở [platforms](../modules/platforms.md): mục 1 (nhãn AI, `AFF_AD_TAG`), mục 2 (chỗ để link theo nền tảng), mục 4 (giới hạn bài khi nuôi kênh mới, giờ đăng), mục 10 (caption/hashtag/CTA theo nền tảng), một phần mục 3 và 6 (5 phong cách video theo kênh, thêm 4 mẫu kịch bản; chưa có video nhiều sản phẩm và kiểm tra trùng). Sau đó làm thêm: mục 3 (kiểm tra trùng bằng dHash, [ops](../modules/ops.md)), mục 6 (video nhiều sản phẩm), mục 8 (`aff doctor`, QC sau ghép, báo Telegram), hook library + chấm hook, phụ đề từng từ. Ngày 23/12 làm nốt: mục 1 (xác nhận nhãn AI trước khi lưu bài), 5 (hook), 9 (tách luồng Muse/FFmpeg, chờ gấp đôi khi lỗi), 12 (nhạc theo tâm trạng, ducking), 13 (ngày sale, thuế, vi phạm); nhịp đăng Loi đã chốt 1–2 bài/kênh/ngày. Còn mở: 11 (đẩy nháp qua API, cần đăng ký app với nền tảng) và phần căn phụ đề bằng whisper của mục 7.

## Hai điểm mâu thuẫn với kế hoạch hiện tại (cần chốt)

1. **Nhịp đăng.** [channels](../business/channels.md) ghi 5–10 bài/kênh/ngày. Nguồn cộng đồng gợi ý 1–2 bài/kênh/ngày, và TikTok cấm tài khoản đẩy "high-volume commercial content". Muốn 50–100 video/ngày ở mức 2–3 bài/kênh thì cần 20–30+ kênh, hoặc coi 50 là trần sản xuất chứ không phải số bài đăng.
2. **Chỗ đặt link.** TikTok chỉ cho link Shopee ở bio (tài khoản doanh nghiệp, ≥ 1.000 follower); giỏ vàng chỉ gắn hàng TikTok Shop. YouTube Shorts không cho link bấm được trong mô tả/comment, đường đi là YouTube Shopping x Shopee. Comment ghim link chỉ còn hợp với Facebook và Threads. Vì vậy **Shopee Video nên là kênh chính** trong tháng đầu.

## Xếp theo tác động

| # | Đề xuất | Vì sao | Làm gì trong `future` | Công sức |
|---|---|---|---|---|
| 1 | Nhãn AI + nhãn quảng cáo mặc định | Luật AI 134/2025 (từ 01/03/2026), Luật Quảng cáo sửa đổi (từ 01/01/2026); Shopee phạt 12 điểm khi không khai AI (bản SG); TikTok/YouTube/Meta đều yêu cầu | Caption luôn có dòng "Video có sử dụng AI · Link tiếp thị liên kết"; checklist trên UI duyệt "đã bật nhãn AI" theo nền tảng, chặn nút "Đã đăng" khi chưa tích | thấp |
| 2 | Shopee Video làm kênh chính + vị trí link theo nền tảng | Giỏ hàng gốc, cần 5 video gốc/30 ngày để mở giỏ; TikTok/YouTube không nhận link Shopee như kế hoạch cũ | Cột `channels.link_mode` (product_tag / bio / comment / youtube_shopping); UI hiện đúng việc cần làm cho từng bài; xuất bản không watermark | thấp |
| 3 | Biến thể khác thật giữa các kênh + kiểm tra trùng | Chính sách unoriginal/inauthentic của Meta (07/2025), YouTube YPP (07/2025), TikTok | Mỗi kênh khác hook, thứ tự cảnh, giọng, nhạc, độ dài; perceptual hash khung hình để chặn hai kênh nhận video gần giống nhau | vừa |
| 4 | Lịch đăng + giới hạn theo tuổi kênh (nuôi kênh) | Kênh mới đăng dồn dễ bị hạn chế; Shopee cần 5 video gốc để mở giỏ | `channels.created_at`, `max_posts_per_day` theo tuổi (ngày 1–14: 1 bài, chủ yếu mẹo/vấn đề, ít link; ngày 15–45: 2; sau đó ≤ 3); slot giờ 12–13h, 20–22h; UI nhắc "đến giờ đăng" | thấp |
| 5 | Thư viện hook + chấm hook trước khi render | Tỉ lệ xem 5 giây là chỉ số quyết định; sản phẩm phải hiện trong 3 giây đầu | Bảng `hook_patterns` (câu hỏi tò mò, giá sốc, nỗi đau…); LLM sinh 3 hook, chấm 0–100, giữ hook cao nhất; luật khung đầu là ảnh sản phẩm; cấu trúc 3P (Vấn đề → Sản phẩm → Bằng chứng), 30–60 giây | thấp |
| 6 | Video nhiều sản phẩm (Top 3, so sánh A/B, combo quà) | Đang chỉ có một kiểu hình một sản phẩm; top-N và so sánh là dạng ra đơn phổ biến | Template JSON `clips[]`/`layers[]` (tiêu đề, ảnh, giá, số thứ tự, ken burns) dịch sang filtergraph FFmpeg, theo cấu trúc editly; mỗi sản phẩm một subid, ghi theo thứ tự trong caption/comment | vừa |
| 7 | Phụ đề từng từ (karaoke) | Kiểu phụ đề chuẩn của video ngắn; hiện chia thời gian theo số ký tự nên lệch | Căn kịch bản đã biết vào `voice.mp3` bằng `stable_whisper.align()` (hoặc whisperX model `vi`), xuất ASS 1–3 từ/cụm, tô từ đang đọc; giữ cách cũ làm dự phòng | thấp |
| 8 | `aff doctor` + báo cáo đêm + QC sau render | 50 video/đêm cần biết sớm muse-bridge/ffmpeg/đĩa có ổn không | Trước khi chạy: gọi `/v1/models`, thử 1 lần TTS + ảnh, kiểm tra ffmpeg, dung lượng đĩa; sau khi ghép: ffprobe thời lượng, có tiếng, 9:16, đoạn im lặng dài; cuối đêm gửi tóm tắt (OK/lỗi/lý do) qua Telegram | thấp |
| 9 | Giới hạn đồng thời tách Muse và FFmpeg, backoff tăng dần | Một pool luồng chung để render FFmpeg chiếm CPU khi Muse đang chờ, hoặc ngược lại | Hai semaphore (`AFF_MUSE_CONCURRENCY`, `AFF_RENDER_CONCURRENCY`), retry có backoff + timeout mỗi bước; chỉ cân nhắc `huey` (SqliteHuey) nếu cần lịch/periodic | vừa |
| 10 | Caption theo nền tảng | Giới hạn ký tự, hashtag, vị trí link khác nhau giữa TikTok/Reels/Shorts/Shopee Video | Bảng `post_versions` (video × kênh × nền tảng) như Mixpost; template có biến `{name}`, `{price}`, `{link}`; nhóm hashtag lưu sẵn; LLM chỉ viết phần thân | thấp |
| 11 | Đẩy nháp qua API chính thức | Bớt việc tải file thủ công mà vẫn "người bấm đăng" (D6) | TikTok Content Posting API luồng **upload vào inbox** (scope `video.upload`, người bấm đăng trong app); YouTube `videos.insert` với `private` + `publishAt`. Cần đăng ký app với từng nền tảng | vừa |
| 12 | Nhạc theo tâm trạng + ducking | Nhạc ngẫu nhiên có thể lệch không khí mẫu nội dung | Thư mục nhạc theo tag (vui, nhẹ, sang); mẫu kịch bản chọn tag; `sidechaincompress` để nhạc nhỏ khi có giọng | thấp |
| 13 | Lịch chiến dịch, thuế, nhật ký vi phạm | Ngày đôi và 25 hằng tháng là đỉnh đơn; Shopee khấu trừ 10% từ 10/2026; điểm phạt Shopee reset theo quý | Planner ưu tiên làm trước ngày đôi 3–5 ngày; `/report` thêm cột sau khấu trừ 10%; bảng `violations` theo kênh, tự giảm nhịp khi bị cảnh cáo | thấp |

## Không nên làm
- Antidetect, đổi IP, giả thiết bị, "warm-up" bằng bot: TikTok cấm vận hành tài khoản hàng loạt và dùng nhiều tài khoản để lách luật. Mỗi kênh phải là tài khoản thật, chủ thể hợp lệ ([content-rules](../business/content-rules.md)).
- Uploader dùng cookie + Playwright (ví dụ `tiktok-uploader`): trái D6.
- Chép code từ repo AGPL (MoneyPrinterV2, ClipForge, Postiz): chỉ học ý tưởng.
- Before/after phóng đại hoặc clip AI đổi màu/kích thước sản phẩm: Shopee phạt (bản SG), Luật Quảng cáo.

## Việc Loi cần làm bằng tay
- Mở điều khoản Shopee Affiliate VN bản "update 01-12-2025" và trang `affiliate.shopee.vn/open_api`, xác nhận quy định cấm, cookie 7 ngày, quy trình Open API (máy không đọc được các trang này).
- Kiểm tra Shopee Video VN đã bắt buộc nút nhãn AI chưa (mới thấy bản Singapore).

## Liên quan
- [open-source-repos](open-source-repos.md) · [platform-rules](platform-rules.md) · [channels](../business/channels.md) · [risks](../risks.md) · [production](../modules/production.md) · [decisions](../architecture/decisions.md)
