"""Thư viện hook: chọn kiểu xoay vòng, prompt yêu cầu nhiều hook, chấm chọn hook tốt nhất."""

import json

from backend.content.hooks import HOOK_PATTERNS, choose_hook, pick_patterns
from backend.content.script import build_messages, parse_script, write_script
from backend.content.templates import TEMPLATES
from backend.core.models import Channel, Product, Video


class LLM:
    def __init__(self, scores):
        self.scores, self.calls = scores, []

    def complete(self, messages, json_mode=False):
        self.calls.append(messages[1]["content"])
        if "Chấm từng hook" in messages[1]["content"]:
            return self.scores if isinstance(self.scores, str) else json.dumps({"scores": self.scores})
        return json.dumps({"hooks": ["Hook một", "Hook hai giá sốc", "Hook ba"], "lines": ["a", "b"], "caption": "c",
                           "hashtags": [], "comment": "", "scene_prompts": []}, ensure_ascii=False)


def test_pick_patterns_rotate():
    a, b = pick_patterns(1, 3), pick_patterns(2, 3)
    assert len({p.key for p in a}) == 3 and [p.key for p in a] != [p.key for p in b]
    assert len(pick_patterns(5, 99)) == len(HOOK_PATTERNS)


def test_choose_hook():
    assert choose_hook(LLM([40, 90, 90]), ["a", "b", "c"], "x") == (1, [40, 90, 90])
    assert choose_hook(LLM("không phải json"), ["a", "b"], "x") == (0, [])
    assert choose_hook(LLM([1]), ["a", "b"], "x") == (0, [])
    assert choose_hook(LLM([1, 2]), ["a"], "x") == (0, [])


def test_prompt_and_parse():
    p = Product(url="u", name="Nồi chiên", price_vnd=1)
    body = build_messages(p, Channel(code="c1", platform="tiktok"), TEMPLATES[0], 1, None, pick_patterns(0, 3))[1]["content"]
    assert '"hooks": đúng 3 câu' in body and '"hooks": ["..."]' in body and '"hook": "..."' not in body
    s = parse_script({"hooks": ["h1", "h2"], "lines": ["a"]}, "review", 1)
    assert s.hook == "h1" and s.hook_alternatives == ["h1", "h2"]
    assert parse_script({"hook": "cũ", "lines": ["a"]}, "review", 1).hook == "cũ"


def test_write_script_picks_best(ses, tmp_path):
    ch = Channel(code="c1", platform="tiktok")
    pr = Product(url="u", name="Nồi chiên")
    ses.add_all([ch, pr])
    ses.commit()
    v = Video(product_id=pr.id, channel_id=ch.id, run_date=__import__("datetime").date(2026, 12, 1))
    ses.add(v)
    ses.commit()
    llm = LLM([50, 95, 70])
    s = write_script(ses, llm, v, tmp_path, 1, hook_variants=3)
    assert s.hook == "Hook hai giá sốc" and s.hook_scores == [50, 95, 70]
    assert v.hook_pattern == pick_patterns(v.id, 3)[1].key == s.hook_pattern
    assert len(llm.calls) == 2
    assert json.loads((tmp_path / "script.json").read_text(encoding="utf-8"))["hook"] == "Hook hai giá sốc"
