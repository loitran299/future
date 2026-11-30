"""Giữ wiki (docs/wiki) không có link gãy và trang mồ côi."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIKI = ROOT / "docs" / "wiki"
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
FENCE = re.compile(r"```.*?```", re.S)  # bỏ link mẫu trong khối code


def _links(md: Path) -> list[Path]:
    targets = []
    for href in LINK.findall(FENCE.sub("", md.read_text(encoding="utf-8"))):
        if "://" in href:
            continue
        targets.append((md.parent / href).resolve())
    return targets


def test_wiki_links_resolve():
    files = [*WIKI.rglob("*.md"), ROOT / "CLAUDE.md"]
    broken = [f"{md.relative_to(ROOT)} -> {t}" for md in files for t in _links(md) if not t.exists()]
    assert not broken, "Link gãy:\n" + "\n".join(broken)


def test_every_page_in_index():
    indexed = set(_links(WIKI / "index.md"))
    missing = [p.relative_to(ROOT) for p in WIKI.rglob("*.md") if p.name != "index.md" or p.parent != WIKI]
    missing = [p for p in missing if (ROOT / p).resolve() not in indexed]
    assert not missing, f"Trang chưa có trong docs/wiki/index.md: {missing}"


def test_every_page_has_summary():
    no_summary = [p.relative_to(ROOT) for p in WIKI.rglob("*.md") if "\nsummary:" not in p.read_text(encoding="utf-8")]
    assert not no_summary, f"Trang thiếu summary trong frontmatter: {no_summary}"
