"""Cấu hình đọc từ biến môi trường / file .env (tiền tố AFF_)."""

from functools import lru_cache
from pathlib import Path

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

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{self.data_dir / 'affiliate.db'}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
