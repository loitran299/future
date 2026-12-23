"""Ngày sale định kỳ của Shopee: ngày đôi (1.1, 2.2, ... 12.12) và ngày 25 hằng tháng.

Trong vài ngày trước đó, kịch bản được dặn nhắc người xem bỏ giỏ chờ sale (không bịa mức giảm),
và trang Vận hành hiện nhắc nhở.
"""

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Sale:
    day: date
    name: str


def sale_on(day: date) -> Sale | None:
    if day.day == day.month:
        return Sale(day, f"{day.day}.{day.month}")
    if day.day == 25:
        return Sale(day, f"25.{day.month}")
    return None


def next_sale(day: date) -> Sale:
    while (s := sale_on(day)) is None:
        day += timedelta(days=1)
    return s


def script_note(run_date: date, lead_days: int) -> str:
    """Lời dặn thêm cho kịch bản của video đăng ngày `run_date`; '' nếu chưa gần ngày sale."""
    s = next_sale(run_date)
    left = (s.day - run_date).days
    if lead_days <= 0 or left > lead_days:
        return ""
    when = "hôm nay" if left == 0 else f"còn {left} ngày nữa"
    return (f"Shopee có đợt sale {s.name} ({when}): có thể nhắc người xem thêm vào giỏ để canh sale. "
            "KHÔNG nói sản phẩm này được giảm bao nhiêu hay chắc chắn có giảm.")
