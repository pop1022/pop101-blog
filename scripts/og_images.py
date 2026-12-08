#!/usr/bin/env python3
"""按 astro-og-canvas 的版式生成 1200×630 OG 图。

字体使用仓库内的 Noto Serif SC Bold 子集（家族名 Noto Serif SC）。
描边与留白对齐 redesign 的 open-graph 路由：顶边 6px #9C4221，
内边距 72，标题 68 / 行高 1.25，描述 34 / 行高 1.45。
"""

from __future__ import annotations

import re
import sys
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "fonts" / "og" / "NotoSerifSC-subset.ttf"
OUT = ROOT / "static" / "open-graph"
POSTS = ROOT / "content" / "posts"
DIST = ROOT / "dist"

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


def dist_pages() -> dict[str, tuple[str, str]]:
    """从构建产物里读 pages：文件名按 HTML 里真正引用的 og:image 来取名。

    Zola 会按 slugify 规则改写页面路径（例如「你好」在 paths="on" 下变成 ni-hao），
    所以按文件名生成会和模板引用的名字对不上。这里以产物为准补齐。
    """
    found: dict[str, tuple[str, str]] = {}
    if not DIST.exists():
        return found
    for html in DIST.rglob("index.html"):
        text = html.read_text(encoding="utf-8")
        name = ""
        for tag in re.findall(r"<meta[^>]*>", text):
            if "og:image" not in tag:
                continue
            match = re.search(r'content=["\']?([^"\'>\s]+)', tag)
            if not match:
                continue
            url = match.group(1)
            if "/open-graph/" in url:
                name = url.split("/open-graph/")[-1]
            break
        if not name.endswith(".png"):
            continue
        title = re.search(r"<title>(.*?)</title>", text)
        desc = re.search(r'<meta[^>]*name=["\']?description["\']?[^>]*>', text)
        title_text = title.group(1).split(" · ")[0].strip() if title else SITE_TITLE
        desc_text = SITE_DESCRIPTION
        if desc:
            match = re.search(r'content=["\']([^"\']*)', desc.group(0))
            if match:
                desc_text = unescape(match.group(1))
        found[name] = (title_text, desc_text)
    return found


def main() -> None:
    if not FONT.exists():
        sys.exit(f"缺少 OG 字体：{FONT}")
    ensure_pillow()
    OUT.mkdir(parents=True, exist_ok=True)
    for slug, (title, description) in pages().items():
        render(title, description, OUT / f"{slug}.png")
        print(f"open-graph/{slug}.png")

    # 构建后再补一遍：以产物里实际引用的文件名为准，顺手删掉没人引用的旧图
    if "--dist" in sys.argv:
        used = dist_pages()
        for name, (title, description) in used.items():
            for target in (OUT / name, DIST / "open-graph" / name):
                target.parent.mkdir(parents=True, exist_ok=True)
                render(title, description, target)
            print(f"open-graph/{name}（按产物补齐）")
        keep = set(used) | {"default.png"}
        for folder in (OUT, DIST / "open-graph"):
            if not folder.is_dir():
                continue
            for stale in folder.glob("*.png"):
                if stale.name not in keep:
                    stale.unlink()
                    print(f"删掉没人引用的 open-graph/{stale.name}")


if __name__ == "__main__":
    main()
