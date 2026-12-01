"""Caption/hashtag theo nền tảng, CTA, giờ đăng rải đều theo giờ vàng."""

import json
from datetime import date

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend.compose.video import ComposeOptions, build_ass
from backend.content.platforms import DEFAULT, PLATFORMS, format_caption, get_platform, parse_hours, spread_slots
from backend.content.script import Script, build_messages
from backend.content.templates import TEMPLATES
from backend.core.models import AffiliateLink, Channel, Product, Video, VideoStatus
from backend.pipeline.runner import queue_ready
from backend.review.service import list_day

D = date(2026, 12, 20)


def test_format_caption_limits():
    yt = PLATFORMS["youtube"]
    out = format_caption("Nồi chiên " * 30, ["#bep", "#noichien", "#shopee", "#review"], yt)
    first, tags = out.split("\n\n")
    assert len(first) <= yt.caption_max + 1 and first.endswith("…")
    assert tags.split() == ["#shorts", "#shopee", "#bep"]  # đúng số lượng, giữ #shopee
    fb = format_caption("Ngắn thôi", ["#a", "#a", "#shopee"], PLATFORMS["facebook"])
    assert fb == "Ngắn thôi\n\n#a #shopee\n"
    assert get_platform("TikTok ").key == "tiktok" and get_platform("zalo") is DEFAULT


def test_hours_and_slots():
    assert parse_hours("21:00, 7:5; sai, 25:00") == ("07:05", "21:00")
    h = ("11:30", "12:30", "18:30", "20:00", "21:00", "22:00")
    assert spread_slots(h, 1) == ["20:00"]
    assert spread_slots(h, 3) == ["11:30", "18:30", "22:00"]
    s8 = spread_slots(h, 8)
    assert s8 == ["11:30", "11:50", "12:30", "18:30", "20:00", "21:00", "22:00", "22:20"]
    assert spread_slots((), 3) == [] and spread_slots(h, 0) == []


def test_prompt_and_cta_follow_platform():
    p = Product(url="u", name="Nồi chiên", price_vnd=100000)
    msgs = build_messages(p, Channel(code="sv01", platform="shopee_video"), TEMPLATES[0], 2)
    assert "Shopee Video" in msgs[1]["content"] and "Bấm giỏ hàng" in msgs[1]["content"]
    script = Script(hook="h", lines=["a"], caption="c", hashtags=[], comment="", scene_prompts=[], template="review")
    ass = build_ass(script, 5, 6, "", ComposeOptions(cta_text="Bấm giỏ hàng ở góc video"))
    assert "Bấm giỏ hàng ở góc video" in ass and "bình luận ghim" not in ass


def test_queue_assigns_slots_and_platform_caption(settings):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    script = {"hook": "h", "lines": ["a"], "caption": "Caption hay", "hashtags": ["#bep", "#shopee"], "comment": "Mua nè", "scene_prompts": [], "template": "review"}
    with Session(engine) as s:
        ch = Channel(code="yt01", platform="youtube", daily_quota=2, post_hours="")
        ch2 = Channel(code="tk01", platform="tiktok", daily_quota=1, post_hours="09:00,13:00,21:00")
        s.add_all([ch, ch2])
        s.commit()
        for i, c in enumerate([ch, ch, ch2]):
            pr = Product(url=f"u{i}", name=f"SP {i}")
            s.add(pr)
            s.commit()
            v = Video(product_id=pr.id, channel_id=c.id, run_date=D, status=VideoStatus.COMPOSED, workdir=f"d/v{i}")
            s.add(v)
            s.commit()
            s.add(AffiliateLink(video_id=v.id, product_id=pr.id, subid=f"{c.code}_20261220_v{v.id}", short_link="https://s.shopee.vn/x"))
            wd = settings.output_dir / v.workdir
            wd.mkdir(parents=True)
            (wd / "script.json").write_text(json.dumps(script), encoding="utf-8")
        s.commit()
    assert queue_ready(engine, D, settings) == 3
    with Session(engine) as s:
        items = list_day(s, settings, D)
    assert [(it["channel"], it["post_slot"]) for it in items] == [("yt01", "12:00"), ("tk01", "13:00"), ("yt01", "22:00")]
    yt = items[0]
    assert yt["caption"].endswith("#shorts #bep #shopee") and "Altered" not in yt["ai_label"] and yt["platform_name"] == "YouTube Shorts"


def test_ad_tag_always_first():
    out = format_caption("Hay", ["#a", "#b", "#c", "#d"], PLATFORMS["facebook"], "#quangcao")
    assert out == "Hay\n\n#quangcao #a #b #c\n"


def test_warmup_quota(settings):
    from backend.pipeline.planner import effective_quota

    s = settings.model_copy(update={"warmup_days": 14, "warmup_quota": 1})
    ch = Channel(code="moi01", platform="tiktok", daily_quota=5, started_on=date(2026, 12, 10))
    assert effective_quota(ch, date(2026, 12, 23), s) == 1
    assert effective_quota(ch, date(2026, 12, 24), s) == 5
