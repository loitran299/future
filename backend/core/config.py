"""Cấu hình đọc từ biến môi trường / file .env (tiền tố AFF_)."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AFF_", env_file=".env", extra="ignore")

    data_dir: Path = Path("./data")
    output_dir: Path = Path("./output")
    database_url: str = ""
    host: str = "127.0.0.1"
    port: int = 8100

    muse_base_url: str = "http://localhost:3939"
    muse_api_key: str = ""
    muse_timeout_s: float = 900.0

    min_price_vnd: int = 50_000
    max_price_vnd: int = 500_000
    reuse_after_days: int = 14

    # Shopee Affiliate Open API (trống = dùng CSV). Chỉ đặt trong .env trên máy, không commit
    shopee_app_id: str = ""
    shopee_secret: str = ""
    shopee_api_url: str = "https://open-api.affiliate.shopee.vn/graphql"
    hunt_pages: int = 1  # số trang (50 sản phẩm) lấy cho mỗi từ khoá, mỗi kiểu xếp
    hunt_min_sold: int = 100
    hunt_min_rating: float = 4.5

    # Sản xuất video (tuần 2)
    workers: int = 4  # số video gọi Muse song song (nên <= số tài khoản Muse đang chạy song song)
    render_concurrency: int = 2  # số video ghép bằng FFmpeg cùng lúc (tốn CPU, tách khỏi luồng chờ Muse)
    max_attempts: int = 3  # lỗi quá số lần này ở một bước thì video chuyển failed
    retry_wait_s: float = 10.0  # chờ (giây, gấp đôi sau mỗi lần lỗi) trước khi thử lại một bước ngay trong lần chạy
    ai_clips: int = 2  # số clip AI mỗi video (0 = chỉ dùng ảnh thật chạy zoom/pan)
    clip_seconds: int = 5
    word_subs: bool = True  # phụ đề hiện từng cụm 1–3 từ, tô màu từ đang đọc
    hook_variants: int = 3  # số hook Muse viết rồi chấm chọn 1 (1 = không chấm)
    qc_min_score: int = 6  # điểm (1–10) tối thiểu để giữ clip AI khi so với ảnh thật
    voice_style: str = "giọng nữ trẻ, miền Nam, vui vẻ, nói nhanh như review TikTok"
    video_width: int = 1080
    video_height: int = 1920
    font_name: str = "Arial"  # font cho phụ đề (Windows có sẵn Arial)
    music_dir: Path | None = None  # thư mục nhạc nền miễn phí bản quyền (mp3), để trống = không nhạc
    music_volume: float = 0.2  # âm lượng lúc không có giọng; khi có giọng nhạc tự nhỏ xuống
    dedup_check: bool = True  # cảnh báo video gần giống video khác trong 30 ngày (trên trang duyệt)
    qc_video: bool = True  # kiểm tra video sau khi ghép (thời lượng, 9:16, có tiếng, im lặng dài)

    # Video nhiều sản phẩm (top N / so sánh)
    multi_every: int = 4  # cứ video thứ N của kênh (đếm mọi ngày) là video nhiều sản phẩm; 0 = tắt
    multi_count: int = 3  # số sản phẩm trong video nhiều sản phẩm (2 = so sánh, 3 = top 3)

    # Đăng bài
    ad_tag: str = "#quangcao"  # dấu hiệu nhận diện quảng cáo trong caption (Luật Quảng cáo 2025); trống = không thêm
    warmup_days: int = 14  # kênh mới trong chừng này ngày đầu...
    warmup_quota: int = 1  # ...chỉ làm tối đa chừng này video mỗi ngày
    violation_slow_days: int = 14  # kênh bị nhắc vi phạm: chừng này ngày chỉ làm 1 video/ngày
    sale_lead_days: int = 3  # nhắc ngày sale trong kịch bản từ mấy ngày trước (0 = không nhắc)

    # Đối soát (tuần 4)
    feedback_weight: float = 1.0  # điểm cộng cho mỗi nghìn đồng hoa hồng thật của sản phẩm
    winner_reuse_days: int = 3  # sản phẩm đã ra đơn được làm video mới sau chừng này ngày (thay vì reuse_after_days)
    tax_rate: float = 0.10  # thuế Shopee khấu trừ trên hoa hồng (từ 10/2026), để ước tính thực nhận
    telegram_bot_token: str = ""  # để trống = không gửi Telegram
    telegram_chat_id: str = ""

    @field_validator("music_dir", mode="before")
    @classmethod
    def _blank_is_none(cls, v):
        """`AFF_MUSIC_DIR=` để trống trong .env là không có nhạc, không phải thư mục hiện tại."""
        return v or None

    @property
    def shopee_ready(self) -> bool:
        return bool(self.shopee_app_id and self.shopee_secret)

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{self.data_dir / 'affiliate.db'}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
