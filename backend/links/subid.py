"""Quy ước subid: `<kênh>_<YYYYMMDD>_v<video_id>` (docs/wiki/business/shopee-affiliate.md).

Mỗi ô Sub_id của Shopee chỉ nhận chữ và số (không nhận `_`), nên khi tạo link subid được tách
thành 3 ô: kênh, ngày, vID. Shopee gộp lại bằng dấu `-` trong báo cáo (`bep01-20261201-v42--`);
`normalize_subid` đưa mọi dạng về subid lưu trong DB.
"""

import re
from datetime import date

_CODE = re.compile(r"^[a-z0-9]{2,16}$")
_ANY = re.compile(r"(?<![a-z0-9])([a-z0-9]{2,16})[_-](\d{8})[_-](v\d+)(?![a-z0-9])")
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


def sub_ids(subid: str) -> list[str]:
    """'bep01_20261201_v42' -> ['bep01', '20261201', 'v42'] để điền Sub_id1..3."""
    return subid.split("_")


def normalize_subid(text: str) -> str:
    """Tìm subid của mình trong một chuỗi (nối bằng `_` hoặc `-`, có thể kèm phần khác); '' nếu không có."""
    m = _ANY.search((text or "").strip().lower())
    return "_".join(m.groups()) if m else ""
