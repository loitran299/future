"""Quy ước subid: `<kênh>_<YYYYMMDD>_v<video_id>` (docs/wiki/business/shopee-affiliate.md).

Ký tự cho phép trong subid của Shopee cần kiểm tra lại trên trang Affiliate khi có
tài khoản; vì vậy chỉ dùng chữ thường, số và dấu `_`.
"""

import re
from datetime import date

_CODE = re.compile(r"^[a-z0-9]{2,16}$")
_SUBID = re.compile(r"^([a-z0-9]{2,16})_(\d{8})_v(\d+)$")


def valid_channel_code(code: str) -> bool:
    return bool(_CODE.match(code))


def make_subid(channel_code: str, run_date: date, video_id: int) -> str:
    if not valid_channel_code(channel_code):
        raise ValueError(f"Mã kênh '{channel_code}' phải gồm 2–16 chữ thường/số, không dấu")
    return f"{channel_code}_{run_date:%Y%m%d}_v{video_id}"


def parse_subid(subid: str) -> tuple[str, date, int] | None:
    """Ngược của make_subid; None nếu không đúng định dạng."""
    m = _SUBID.match(subid.strip())
    if not m:
        return None
    d = m.group(2)
    return m.group(1), date(int(d[:4]), int(d[4:6]), int(d[6:])), int(m.group(3))
