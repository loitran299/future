"""Interface chung cho nhà cung cấp AI (mẫu từ video-auto). Pipeline chỉ gọi qua đây,
nên đổi Muse sang nhà cung cấp khác chỉ cần adapter mới (docs/wiki/architecture/decisions.md D4)."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class GenResult:
    path: Path
    cost_usd: float = 0.0  # Muse: 0; nhà cung cấp trả tiền thì ghi chi phí thật
    meta: dict = field(default_factory=dict)


@dataclass
class I2VRequest:
    image: Path | str  # file ảnh hoặc URL; ảnh sản phẩm thật làm khung đầu
    prompt: str
    seconds: float = 5
    size: str = "720x1280"  # 9:16


class LLMProvider(Protocol):
    def complete(self, messages: list[dict], json_mode: bool = False) -> str: ...


class ImageProvider(Protocol):
    def generate_image(self, prompt: str, out: Path, size: str = "1024x1792") -> GenResult: ...


class VideoGenProvider(Protocol):
    def generate_video(self, req: I2VRequest, out: Path) -> GenResult: ...


class TTSProvider(Protocol):
    def synthesize(self, text: str, out: Path, instructions: str = "") -> GenResult: ...


class VLMProvider(Protocol):
    def ask(self, images: Path | str | list[Path | str], question: str, json_mode: bool = True) -> str: ...
