"""Bảng dữ liệu (docs/wiki/architecture/data-model.md).

Bảng `commissions` nhập từ báo cáo hoa hồng Shopee (tuần 4).
"""

from datetime import date, datetime, timezone
from enum import StrEnum

from sqlmodel import Field, SQLModel, UniqueConstraint


def _now() -> datetime:
    return datetime.now(timezone.utc)


class VideoStatus(StrEnum):
    """Vòng đời một video. Thứ tự khai báo là thứ tự đi qua."""

    PLANNED = "planned"  # đã chọn sản phẩm + kênh + subid, chờ short link
    LINK_READY = "link_ready"  # đã có short link
    SCRIPTED = "scripted"
    MEDIA_READY = "media_ready"
    COMPOSED = "composed"
    QUEUED = "queued"  # nằm trong hàng chờ đăng
    APPROVED = "approved"
    REJECTED = "rejected"
    POSTED = "posted"
    FAILED = "failed"


class Product(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    url: str = Field(unique=True, index=True)  # link sản phẩm gốc (đã bỏ tham số theo dõi)
    shop_id: str = ""
    item_id: str = ""
    name: str
    price_vnd: int = 0
    commission_rate: float = 0.0  # 0.05 = 5%
    sold: int = 0
    rating: float = 0.0
    category: str = ""
    image_urls: str = ""  # nhiều ảnh, ngăn cách bằng dấu xuống dòng
    source: str = "csv"
    score: float = 0.0
    last_used_on: date | None = None
    orders: int = 0  # số đơn có tính hoa hồng (không tính đơn huỷ), cập nhật khi đối soát
    commission_earned_vnd: int = 0  # tổng hoa hồng các đơn đó
    imported_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class Channel(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    code: str = Field(unique=True, index=True)  # ngắn, dùng trong subid, vd "bep01"
    platform: str  # shopee_video | tiktok | facebook | youtube | threads | ...
    name: str = ""
    niche: str = ""  # ngành/ngách, so khớp với Product.category (không phân biệt hoa thường)
    keywords: str = ""  # từ khoá tìm sản phẩm qua Open API, cách nhau dấu phẩy; trống = dùng niche
    daily_quota: int = 2  # số bài tối đa mỗi ngày (Loi 01/12: 1–2 bài/kênh/ngày)
    post_hours: str = ""  # giờ đăng của kênh, vd "11:30,19:00,21:00"; trống = giờ vàng mặc định của nền tảng
    started_on: date | None = None  # ngày kênh bắt đầu đăng; trống = ngày thêm kênh. Dùng để giới hạn bài khi nuôi kênh
    video_style: str = ""  # phong cách hình (backend/compose/styles.py); trống = tự chọn theo mã kênh
    voice_style: str = ""  # gợi ý giọng đọc cố định của kênh, vd "giọng nữ trẻ, vui, nói nhanh"
    enabled: bool = True
    slow_until: date | None = None  # bị nhắc vi phạm: tới hết ngày này chỉ làm 1 video/ngày
    paused_until: date | None = None  # tạm nghỉ: tới hết ngày này không làm video
    created_at: datetime = Field(default_factory=_now)


class Video(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("channel_id", "product_id", "run_date"),)

    id: int | None = Field(default=None, primary_key=True)
    product_id: int = Field(foreign_key="product.id", index=True)
    channel_id: int = Field(foreign_key="channel.id", index=True)
    run_date: date = Field(index=True)
    status: VideoStatus = VideoStatus.PLANNED
    kind: str = "single"  # single | multi (top N / so sánh: thêm sản phẩm ở bảng video_item)
    template: str = ""  # mẫu kịch bản
    hook_pattern: str = ""  # kiểu hook đã chọn (backend/content/hooks.py)
    attempts: int = 0  # số lần lỗi ở bước hiện tại; quá AFF_MAX_ATTEMPTS thì chuyển failed
    error: str | None = None
    reject_reason: str = ""  # lý do người duyệt bỏ video (sai sản phẩm, giọng lỗi, nhàm...)
    frame_hash: str = ""  # mã 3 khung hình để phát hiện video gần giống (backend/ops/dedup.py)
    dup_of: int | None = None  # id video gần giống nhất (chỉ cảnh báo trên trang duyệt)
    post_slot: str = ""  # giờ nên đăng (HH:MM), gán khi vào hàng chờ
    workdir: str = ""  # thư mục chứa file của video (tương đối với AFF_OUTPUT_DIR)
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class VideoItem(SQLModel, table=True):
    """Sản phẩm thêm của video nhiều sản phẩm (sản phẩm chính vẫn ở `video.product_id`).

    Mỗi sản phẩm thêm có short link riêng nhưng dùng chung subid của video, để đối soát
    vẫn quy về video đó.
    """

    __tablename__ = "video_item"
    __table_args__ = (UniqueConstraint("video_id", "product_id"),)

    id: int | None = Field(default=None, primary_key=True)
    video_id: int = Field(foreign_key="video.id", index=True)
    product_id: int = Field(foreign_key="product.id", index=True)
    position: int = 1  # 0 là sản phẩm chính (không lưu ở đây), sản phẩm thêm từ 1
    short_link: str = ""


class AffiliateLink(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    video_id: int = Field(foreign_key="video.id", unique=True)
    product_id: int = Field(foreign_key="product.id", index=True)
    subid: str = Field(unique=True, index=True)
    short_link: str = ""  # trống cho tới khi nhập từ trang Shopee Affiliate / Open API
    created_at: datetime = Field(default_factory=_now)


class Post(SQLModel, table=True):
    """Một bài đã đăng tay của một video (mỗi video đăng đúng một kênh, một lần)."""

    id: int | None = Field(default=None, primary_key=True)
    video_id: int = Field(foreign_key="video.id", unique=True)
    channel_id: int = Field(foreign_key="channel.id", index=True)
    url: str = ""  # URL bài trên nền tảng, người dán vào UI
    posted_at: datetime = Field(default_factory=_now, index=True)
    ai_labeled: bool = False  # người đăng xác nhận đã bật nhãn nội dung AI trên nền tảng
    comment_pinned: bool = False  # đã dán và ghim comment link dưới bài chưa
    created_at: datetime = Field(default_factory=_now)


class Violation(SQLModel, table=True):
    """Nhật ký vi phạm/cảnh báo nền tảng gửi cho kênh, người nhập tay trên trang Vận hành."""

    id: int | None = Field(default=None, primary_key=True)
    channel_id: int = Field(foreign_key="channel.id", index=True)
    happened_on: date = Field(index=True)
    kind: str = ""  # xem backend/channels/service.py VIOLATION_KINDS
    note: str = ""
    created_at: datetime = Field(default_factory=_now)


class CommissionStatus(StrEnum):
    PENDING = "pending"  # đang chờ xác nhận
    COMPLETED = "completed"  # đơn hoàn thành, hoa hồng đã xác nhận
    CANCELLED = "cancelled"  # huỷ/hoàn/chưa thanh toán: không tính tiền


class Commission(SQLModel, table=True):
    """Một dòng sản phẩm trong báo cáo đơn hàng Shopee Affiliate. Nhập lại thì cập nhật."""

    __table_args__ = (UniqueConstraint("order_id", "item_key"),)

    id: int | None = Field(default=None, primary_key=True)
    order_id: str = Field(index=True)
    item_key: str = ""  # item id (+ model id) để phân biệt nhiều sản phẩm trong một đơn
    item_name: str = ""
    subid: str = Field(default="", index=True)  # subid của mình tìm thấy trong các cột Sub_id; trống nếu không khớp
    video_id: int | None = Field(default=None, foreign_key="video.id", index=True)
    channel_code: str = ""
    status: CommissionStatus = CommissionStatus.PENDING
    status_raw: str = ""
    order_value_vnd: int = 0
    commission_vnd: int = 0
    ordered_at: datetime | None = None
    imported_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class MuseUsage(SQLModel, table=True):
    """Mỗi lần gọi muse-bridge một dòng, để theo dõi quota và lỗi."""

    __tablename__ = "muse_usage"

    id: int | None = Field(default=None, primary_key=True)
    kind: str = Field(index=True)  # chat | image | video | speech | vision
    ok: bool = True
    status_code: int = 0
    error_code: str = ""
    seconds: float = 0.0
    video_id: int | None = Field(default=None, foreign_key="video.id")
    note: str = ""
    created_at: datetime = Field(default_factory=_now, index=True)
