"""Thư viện kiểu hook (câu mở đầu 3 giây) và chấm hook trước khi làm hình.

Mỗi video Muse viết vài hook theo các kiểu khác nhau (xoay vòng theo id video), rồi một lần
gọi Muse nữa chấm 0–100 để giữ hook tốt nhất. Kiểu hook được lưu ở `videos.hook_pattern` để
đối soát xem kiểu nào ra đơn (`aff report --by hook`).
"""

import json
from dataclasses import dataclass

from backend.providers.base import LLMProvider


@dataclass(frozen=True)
class HookPattern:
    key: str
    name: str
    guide: str


HOOK_PATTERNS: list[HookPattern] = [
    HookPattern("question", "Câu hỏi tò mò", "hỏi một câu khiến người xem muốn biết đáp án, vd 'Sao giờ mới biết món này?'"),
    HookPattern("price", "Giá bất ngờ", "nhấn vào giá thật trong dữ liệu so với cảm giác đắt, không bịa giảm giá"),
    HookPattern("pain", "Nỗi đau quen thuộc", "nêu một phiền toái hằng ngày mà sản phẩm giải quyết"),
    HookPattern("result", "Kết quả trước", "nói ngay kết quả/ấn tượng mạnh nhất khi dùng"),
    HookPattern("mistake", "Sai lầm hay gặp", "kiểu 'Đừng mua ... khi chưa xem cái này' hoặc 'Nhiều người dùng sai ...'"),
    HookPattern("social", "Nhiều người đã mua", "dựa vào số đã bán/đánh giá thật trong dữ liệu"),
    HookPattern("pov", "POV", "mở bằng 'POV: ...' một tình huống đời thường"),
    HookPattern("secret", "Mẹo ít ai biết", "hé lộ một mẹo dùng sản phẩm ít người biết"),
]
BY_KEY = {p.key: p for p in HOOK_PATTERNS}


def pick_patterns(video_id: int, n: int) -> list[HookPattern]:
    """n kiểu hook khác nhau, xoay vòng theo id video để các video không cùng kiểu."""
    k = len(HOOK_PATTERNS)
    return [HOOK_PATTERNS[(video_id * n + i) % k] for i in range(min(n, k))]


def score_messages(hooks: list[str], product_name: str) -> list[dict]:
    listing = "\n".join(f"{i}. {h}" for i, h in enumerate(hooks))
    return [
        {"role": "system", "content": "Bạn là biên tập viên video ngắn bán hàng, chấm hook (câu mở đầu 3 giây) thật khắt khe."},
        {"role": "user", "content": f"""Sản phẩm: {product_name}
Chấm từng hook 0–100 theo: gây tò mò để xem tiếp (40), nói rõ hoặc gợi đúng sản phẩm (25), ngắn gọn dễ đọc to dưới 12 từ (20),
không hứa hẹn sai sự thật/clickbait lừa dối (15; vi phạm thì tối đa 20 điểm).

{listing}

Trả đúng một JSON: {{"scores": [số điểm theo đúng thứ tự trên]}}"""},
    ]


def choose_hook(llm: LLMProvider, hooks: list[str], product_name: str) -> tuple[int, list[int]]:
    """(vị trí hook tốt nhất, điểm từng hook). Chấm lỗi thì giữ hook đầu, điểm rỗng."""
    if len(hooks) < 2:
        return 0, []
    try:
        data = json.loads(llm.complete(score_messages(hooks, product_name), json_mode=True))
        scores = [int(float(x)) for x in data.get("scores", [])][: len(hooks)]
    except (ValueError, TypeError, AttributeError):
        return 0, []
    if len(scores) != len(hooks):
        return 0, []
    return max(range(len(hooks)), key=lambda i: (scores[i], -i)), scores
