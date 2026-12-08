#!/usr/bin/env python3
"""按 astro-og-canvas 的版式生成 1200×630 OG 图。

字体使用仓库内的 Noto Serif SC Bold 子集（家族名 Noto Serif SC）。
描边与留白对齐 redesign 的 open-graph 路由：顶边 6px #9C4221，
内边距 72，标题 68 / 行高 1.25，描述 34 / 行高 1.45。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "fonts" / "og" / "NotoSerifSC-subset.ttf"
OUT = ROOT / "static" / "open-graph"
POSTS = ROOT / "content" / "posts"

SITE_TITLE = "pop101"
SITE_DESCRIPTION = (
    "pop101 的个人技术博客 —— 记录 AI 工具、开源项目与各种折腾过程中踩过的坑和学到的东西。"
)

WIDTH = 1200
HEIGHT = 630
PADDING = 72
BORDER = 6
BG = (250, 247, 242)
BORDER_COLOR = (156, 66, 33)
TITLE_COLOR = (41, 36, 32)
DESC_COLOR = (111, 101, 92)


def ensure_pillow():
    try:
        from PIL import Image, ImageDraw, ImageFont  # noqa: F401
    except ImportError:
        import subprocess

        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--user", "pillow"],
            stdout=subprocess.DEVNULL,
        )


def parse_front_matter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data: dict[str, str] = {}
    for line in parts[1].splitlines():
        match = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip().strip("'\"")
        data[key] = value
    return data


def wrap(text: str, font, width: float) -> list[str]:
    lines: list[str] = []
    current = ""
    for char in text:
        trial = current + char
        if font.getlength(trial) <= width or not current:
            current = trial
        else:
            lines.append(current)
            current = char
    if current:
        lines.append(current)
    return lines or [""]


def render(title: str, description: str, dest: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    title_font = ImageFont.truetype(str(FONT), 68)
    desc_font = ImageFont.truetype(str(FONT), 34)
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH - 1, BORDER - 1), fill=BORDER_COLOR)

    left = PADDING
    top = PADDING + BORDER
    text_width = WIDTH - PADDING * 3
    y = float(top)
    for line in wrap(title, title_font, text_width):
        draw.text((left, y), line, font=title_font, fill=TITLE_COLOR)
        y += 68 * 1.25
    y += PADDING / 3
    for line in wrap(description, desc_font, text_width):
        draw.text((left, y), line, font=desc_font, fill=DESC_COLOR)
        y += 34 * 1.45

    dest.parent.mkdir(parents=True, exist_ok=True)
    image.save(dest, format="PNG")


def pages() -> dict[str, tuple[str, str]]:
    found = {"default": (SITE_TITLE, SITE_DESCRIPTION)}
    if not POSTS.exists():
        return found
    for path in sorted(POSTS.glob("*.md")):
        if path.name.startswith("_"):
            continue
        data = parse_front_matter(path.read_text(encoding="utf-8"))
        if data.get("draft", "").lower() == "true":
            continue
        found[path.stem] = (data.get("title") or path.stem, data.get("description") or "")
    return found


def main() -> None:
    if not FONT.exists():
        sys.exit(f"缺少 OG 字体：{FONT}")
    ensure_pillow()
    OUT.mkdir(parents=True, exist_ok=True)
    for slug, (title, description) in pages().items():
        render(title, description, OUT / f"{slug}.png")
        print(f"open-graph/{slug}.png")


if __name__ == "__main__":
    main()
