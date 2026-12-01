"""Nguồn sản phẩm từ file CSV (dùng khi chưa có Shopee Affiliate Open API).

Nhận CSV xuất từ trang Shopee Affiliate hoặc tự gõ. Tên cột linh hoạt (tiếng Việt
hoặc tiếng Anh, có dấu hay không đều được), xem `COLUMN_ALIASES`.
"""

import csv
import io
import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class ProductRow:
    url: str
    name: str
    shop_id: str = ""
    item_id: str = ""
    price_vnd: int = 0
    commission_rate: float = 0.0
    sold: int = 0
    rating: float = 0.0
    category: str = ""
    image_urls: list[str] = field(default_factory=list)


class ProductSource(Protocol):
    """Mọi nguồn sản phẩm (CSV, Open API...) trả về danh sách ProductRow."""

    def fetch(self) -> list[ProductRow]: ...


def _key(s: str) -> str:
    """Chuẩn hóa tên cột: bỏ dấu, chữ thường, chỉ giữ chữ và số."""
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", s.lower())


COLUMN_ALIASES: dict[str, list[str]] = {
    "url": ["url", "link", "productlink", "linksanpham", "offerlink", "productUrl"],
    "name": ["name", "productname", "tensanpham", "ten", "title"],
    "price_vnd": ["price", "gia", "giaban", "pricevnd"],
    "commission_rate": ["commission", "commissionrate", "hoahong", "tylehoahong", "tilehoahong"],
    "sold": ["sold", "sales", "daban", "luotban", "soluongban"],
    "rating": ["rating", "ratingstar", "danhgia", "sao"],
    "category": ["category", "nganhhang", "danhmuc", "nganh"],
    "image_urls": ["image", "images", "imageurl", "anh", "hinhanh", "linkanh"],
}
_ALIAS_TO_FIELD = {_key(a): f for f, aliases in COLUMN_ALIASES.items() for a in aliases}

_ID_PATTERNS = [
    re.compile(r"-i\.(\d+)\.(\d+)"),  # https://shopee.vn/Ten-sp-i.<shop>.<item>
    re.compile(r"/product/(\d+)/(\d+)"),  # https://shopee.vn/product/<shop>/<item>
]


def parse_ids(url: str) -> tuple[str, str]:
    """Lấy (shop_id, item_id) từ link Shopee; ('', '') nếu không nhận ra."""
    for p in _ID_PATTERNS:
        m = p.search(url)
        if m:
            return m.group(1), m.group(2)
    return "", ""


def canonical_url(url: str) -> str:
    """Link chuẩn để chống trùng: shopee.vn/product/<shop>/<item>, hoặc link gốc bỏ query."""
    shop, item = parse_ids(url)
    if shop:
        return f"https://shopee.vn/product/{shop}/{item}"
    return url.split("?", 1)[0].strip()


def parse_int(text: str) -> int:
    """'99.000₫' -> 99000, '1,2k' -> 1200, '3tr' -> 3000000, '' -> 0."""
    t = text.strip().lower().replace(" ", "")
    if not t:
        return 0
    mult = 1
    for suffix, m in (("tr", 1_000_000), ("m", 1_000_000), ("k", 1_000)):
        if t.endswith(suffix) or t.endswith(suffix + "+"):
            mult = m
            t = t.rstrip("+")[: -len(suffix)]
            break
    t = re.sub(r"[^0-9.,]", "", t)
    if not t:
        return 0
    if mult > 1:  # '1,2k' hoặc '1.2k': dấu là phần thập phân
        return int(round(float(t.replace(",", ".")) * mult))
    return int(re.sub(r"[.,]", "", t))  # '99.000' / '99,000': dấu là phân cách nghìn


def parse_rate(text: str) -> float:
    """'10%' -> 0.10, '0.1' -> 0.10, '10' -> 0.10."""
    t = text.strip().replace(",", ".").rstrip("%").strip()
    if not t:
        return 0.0
    v = float(t)
    return v / 100 if (v > 1 or "%" in text) else v


def parse_float(text: str) -> float:
    t = text.strip().replace(",", ".")
    try:
        v = float(t) if t else 0.0
    except ValueError:
        return 0.0
    return 0.0 if math.isnan(v) else v


def _is_image_ref(ref: str) -> bool:
    """Link ảnh http(s), hoặc đường dẫn ảnh trên máy (tuyệt đối, không có dấu cách) đang tồn tại."""
    if ref.startswith(("http://", "https://")):
        return True
    return bool(ref) and Path(ref).is_absolute() and Path(ref).is_file()


class CsvProductSource:
    def __init__(self, path: Path | None = None, text: str | None = None):
        if (path is None) == (text is None):
            raise ValueError("Cần đúng một trong hai: path hoặc text")
        self.path, self.text = path, text

    def fetch(self) -> list[ProductRow]:
        raw = self.text if self.text is not None else self.path.read_text(encoding="utf-8-sig")
        sample = raw[:2048]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(io.StringIO(raw), dialect=dialect)
        mapping = {col: _ALIAS_TO_FIELD.get(_key(col or "")) for col in reader.fieldnames or []}
        if "url" not in mapping.values() or "name" not in mapping.values():
            raise ValueError(f"CSV cần ít nhất cột link và tên sản phẩm. Các cột đang có: {reader.fieldnames}")

        rows: list[ProductRow] = []
        for rec in reader:
            v = {f: (rec.get(col) or "").strip() for col, f in mapping.items() if f}
            if not v.get("url") or not v.get("name"):
                continue
            shop, item = parse_ids(v["url"])
            images = [u for u in (x.strip() for x in re.split(r"[\s|;]+", v.get("image_urls", ""))) if _is_image_ref(u)]
            rows.append(
                ProductRow(
                    url=canonical_url(v["url"]),
                    name=v["name"],
                    shop_id=shop,
                    item_id=item,
                    price_vnd=parse_int(v.get("price_vnd", "")),
                    commission_rate=parse_rate(v.get("commission_rate", "")),
                    sold=parse_int(v.get("sold", "")),
                    rating=parse_float(v.get("rating", "")),
                    category=v.get("category", ""),
                    image_urls=images,
                )
            )
        return rows
