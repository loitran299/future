"""Bộ dựng kênh: prompt theo nền tảng, cắt bio, ảnh lỗi không làm hỏng, file kit.md."""

import json

import pytest

from backend.channels.kit import WARMUP, build_kit_messages, make_kit
from backend.core.models import Channel

DATA = {
    "names": ["Bếp Nhà Xinh", "Góc Bếp Rẻ"], "handles": ["bep.nha xinh", "gocbepre"],
    "bio": "Review đồ bếp giá tốt 🍳 " + "x" * 200, "page_about": "Kênh review.", "intro_ideas": ["Giới thiệu kênh"],
    "avatar_prompt": "flat icon of a pan", "cover_prompt": "kitchen banner",
}


class LLM:
    def __init__(self, data):
        self.data, self.msgs = data, None

    def complete(self, messages, json_mode=False):
        self.msgs = messages
        return json.dumps(self.data, ensure_ascii=False)


class Img:
    def generate_image(self, prompt, out, size="1024x1792"):
        if "banner" in prompt:
            raise RuntimeError("hết quota")
        out.write_bytes(b"png")


def test_make_kit(tmp_path):
    ch = Channel(code="bep01", platform="tiktok", niche="đồ bếp")
    llm = LLM(DATA)
    kit = make_kit(ch, tmp_path, llm, Img())
    assert "TikTok" in llm.msgs[1]["content"] and "dưới 80 ký tự" in llm.msgs[1]["content"]
    assert len(kit.bio) == 80 and kit.handles[0] == "bep.nhaxinh"
    assert kit.avatar == "avatar.png" and kit.cover == "" and (tmp_path / "avatar.png").exists()
    md = (tmp_path / "kit.md").read_text(encoding="utf-8")
    assert "Bếp Nhà Xinh" in md and "- [ ] " + WARMUP["tiktok"][0] in md and "1.000 follower" in md
    assert json.loads((tmp_path / "kit.json").read_text(encoding="utf-8"))["names"][1] == "Góc Bếp Rẻ"


def test_kit_requires_name_and_bio(tmp_path):
    with pytest.raises(ValueError):
        make_kit(Channel(code="x1", platform="facebook"), tmp_path, LLM({"names": [], "bio": ""}))


def test_facebook_prompt():
    msgs = build_kit_messages(Channel(code="fb01", platform="facebook"))
    assert "Facebook Reels" in msgs[1]["content"] and "255" in msgs[1]["content"]
