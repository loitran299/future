"""Adapter Shopee Affiliate Open API (GraphQL): tìm sản phẩm, tạo short link, báo cáo đơn hàng.

Cần AppID/Secret trong trang Shopee Affiliate (tài khoản đã được duyệt), đặt ở `.env` trên máy.
Tên trường và quy tắc ký theo tài liệu cộng đồng đã đối chiếu (docs/wiki/modules/shopee-api.md);
chưa chạy với tài khoản thật.
"""

import hashlib
import json
import time
from collections.abc import Callable

import httpx

from backend.core.config import Settings

RATE_LIMITED = 10030
PAGE_MAX = 50  # số sản phẩm mỗi trang
REPORT_PAGE = 500  # tối đa của conversionReport
REPORT_MAX_DAYS = 90  # Shopee chỉ cho xem khoảng 3 tháng


class ShopeeError(RuntimeError):
    def __init__(self, code: int, message: str):
        super().__init__(f"Shopee Open API lỗi {code}: {message}")
        self.code = code


def sign(app_id: str, secret: str, timestamp: int, payload: str) -> str:
    """SHA256(AppId + Timestamp + Payload + Secret), không phải HMAC."""
    return hashlib.sha256(f"{app_id}{timestamp}{payload}{secret}".encode()).hexdigest()


def _lit(v) -> str:
    """Giá trị Python -> literal GraphQL (chuỗi GraphQL thoát ký tự giống JSON)."""
    return json.dumps(v, ensure_ascii=False)


def _args(**kw) -> str:
    items = [f"{k}: {_lit(v)}" for k, v in kw.items() if v not in (None, "")]
    return f"({', '.join(items)})" if items else ""


class ShopeeClient:
    def __init__(self, app_id: str, secret: str, url: str, transport: httpx.BaseTransport | None = None,
                 sleep: Callable[[float], None] = time.sleep, max_tries: int = 4):
        self.app_id, self.secret, self.url = app_id, secret, url
        self.http = httpx.Client(timeout=30, transport=transport)
        self.sleep, self.max_tries = sleep, max_tries

    def query(self, text: str) -> dict:
        """Gửi một câu GraphQL, trả `data`. Bị giới hạn tốc độ thì chờ tăng dần rồi thử lại."""
        payload = json.dumps({"query": text}, ensure_ascii=False)
        for attempt in range(1, self.max_tries + 1):
            ts = int(time.time())
            auth = f"SHA256 Credential={self.app_id}, Timestamp={ts}, Signature={sign(self.app_id, self.secret, ts, payload)}"
            try:
                r = self.http.post(self.url, content=payload.encode(), headers={"Content-Type": "application/json", "Authorization": auth})
                body = r.json()
            except httpx.HTTPError as e:
                raise ShopeeError(0, f"không gọi được {self.url}: {e}") from e
            except ValueError:
                body = {}
            errors = body.get("errors") if isinstance(body, dict) else None
            if errors:
                ext = errors[0].get("extensions") or {}
                code, message = int(ext.get("code") or 0), str(ext.get("message") or errors[0].get("message") or "không rõ")
            elif r.status_code != 200 or not isinstance(body, dict) or not body.get("data"):
                code, message = r.status_code, r.text[:200]
            else:
                return body["data"]
            if (code == RATE_LIMITED or r.status_code == 429) and attempt < self.max_tries:
                self.sleep(5 * 2 ** (attempt - 1))
                continue
            raise ShopeeError(code, message)
        raise AssertionError("không tới được đây")

    def product_offers(self, keyword: str = "", sort_type: int = 2, page: int = 1, limit: int = PAGE_MAX) -> tuple[list[dict], bool]:
        """Một trang sản phẩm có hoa hồng. `sort_type`: 2 bán chạy, 5 hoa hồng cao. Trả (sản phẩm, còn trang sau)."""
        args = _args(keyword=keyword, sortType=sort_type, page=page, limit=limit)
        data = self.query(f"""{{ productOfferV2{args} {{
  nodes {{ itemId shopId productName productLink imageUrl priceMin priceMax commissionRate sales ratingStar }}
  pageInfo {{ page limit hasNextPage }}
}} }}""")["productOfferV2"]
        return data.get("nodes") or [], bool((data.get("pageInfo") or {}).get("hasNextPage"))

    def short_link(self, url: str, sub_ids: list[str]) -> str:
        """Short link affiliate; tối đa 5 sub id, chỉ chữ và số."""
        if len(sub_ids) > 5 or any(not x.isascii() or not x.isalnum() for x in sub_ids):
            raise ValueError(f"Sub id chỉ gồm chữ và số, tối đa 5: {sub_ids}")
        text = f"mutation {{ generateShortLink(input: {{originUrl: {_lit(url)}, subIds: {_lit(sub_ids)}}}) {{ shortLink }} }}"
        link = (self.query(text).get("generateShortLink") or {}).get("shortLink") or ""
        if not link.startswith("http"):
            raise ShopeeError(0, f"không nhận được short link cho {url}")
        return link

    def conversions(self, start_ts: int, end_ts: int) -> list[dict]:
        """Mọi đơn đặt trong khoảng thời gian. scrollId chỉ sống 30 giây nên lấy hết trang rồi mới xử lý."""
        out: list[dict] = []
        scroll = ""
        while True:
            args = _args(purchaseTimeStart=start_ts, purchaseTimeEnd=end_ts, limit=REPORT_PAGE, scrollId=scroll)
            data = self.query(f"""{{ conversionReport{args} {{
  nodes {{ conversionId purchaseTime utmContent orders {{ orderId orderStatus items {{
    itemId modelId itemName itemPrice qty actualAmount itemTotalCommission fraudStatus }} }} }}
  pageInfo {{ limit hasNextPage scrollId }}
}} }}""")["conversionReport"]
            nodes, info = data.get("nodes") or [], data.get("pageInfo") or {}
            out += nodes
            nxt = info.get("scrollId") or ""
            if not nodes or not info.get("hasNextPage") or not nxt or nxt == scroll:
                return out
            scroll = nxt


def make_client(settings: Settings) -> ShopeeClient | None:
    """Client nếu đã cấu hình AppID/Secret, ngược lại None (hệ thống dùng CSV)."""
    if not settings.shopee_ready:
        return None
    return ShopeeClient(settings.shopee_app_id, settings.shopee_secret, settings.shopee_api_url)
