"""Mẫu kịch bản xoay vòng (docs/wiki/workflows/daily-run.md bước 3).

Mỗi mẫu là một cách kể khác nhau để video của cùng kênh không lặp cấu trúc.
Thêm mẫu: thêm một phần tử vào TEMPLATES, giữ `key` ngắn, không dấu.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Template:
    key: str
    name: str
    guide: str
    mood: str = "vui"  # tên thư mục con trong AFF_MUSIC_DIR: vui | nhe | sang | soi


TEMPLATES: list[Template] = [
    Template("review", "Review nhanh", "Mở bằng kết quả/ấn tượng mạnh nhất, rồi 2–3 điểm đáng tiền, kết bằng giá và lời mời xem link."),
    Template("problem", "Nỗi đau → giải pháp", "Mở bằng một phiền toái quen thuộc hằng ngày, giới thiệu sản phẩm như cách giải quyết, nêu 2 điểm cụ thể.", "nhe"),
    Template("reasons", "3 lý do nên mua", "Hook kiểu 'đây là 3 lý do...', mỗi câu một lý do cụ thể, câu cuối chốt giá."),
    Template("tips", "Mẹo dùng", "Hook là một mẹo bất ngờ, hướng dẫn 2–3 cách dùng hay của sản phẩm, kết bằng nơi mua.", "nhe"),
    Template("price", "Săn deal", "Hook nhấn vào giá/độ đáng tiền so với ngoài tiệm, nêu số đã bán và đánh giá để tạo tin tưởng.", "soi"),
    Template("pov", "POV tình huống", "Hook dạng 'POV: bạn ...' kể một tình huống đời thường, sản phẩm xuất hiện giải quyết tình huống, giọng hài hước nhẹ."),
    Template("faq", "Hỏi đáp", "Hook là câu hỏi người mua hay thắc mắc, trả lời 2–3 câu hỏi thường gặp chỉ bằng dữ liệu được cho, kết bằng giá.", "nhe"),
    Template("before", "Trước và sau", "Hook nói cảnh 'trước khi có' (bất tiện), rồi 'sau khi có' thay đổi thế nào, không hứa hẹn quá mức.", "nhe"),
    Template("first", "Ấn tượng đầu tiên", "Như người vừa nhận hàng: hook nói cảm nhận đầu tiên, 2–3 chi tiết thấy được từ ảnh, kết bằng giá đáng không.", "sang"),
    Template("gift", "Gợi ý quà tặng", "Hook gợi ý món quà cho người thân/bạn bè, nêu vì sao hợp làm quà, kết bằng giá.", "sang"),
]
# Mẫu cho video nhiều sản phẩm (không xoay vòng cùng mẫu thường)
MULTI_TEMPLATES: list[Template] = [
    Template("topn", "Top món đáng mua", "Hook kiểu 'Top {n} món ... đáng mua nhất', mỗi câu giới thiệu đúng 1 món theo thứ tự đã cho (gọi số thứ tự), câu cuối chốt mời xem link từng món.", "soi"),
    Template("compare", "So sánh 2 món", "Hook đặt câu hỏi nên chọn món nào, câu 1 nói món 1 hợp với ai, câu 2 nói món 2 hợp với ai, chỉ dựa vào giá/đã bán/đánh giá được cho, không chê sản phẩm.", "nhe"),
]
BY_KEY = {t.key: t for t in [*TEMPLATES, *MULTI_TEMPLATES]}
