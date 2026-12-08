#!/usr/bin/env python3
"""把自托管的中日韩字体按 unicode-range 切片，让首屏只下载用得到的字形。

输入：fonts/src/*.woff2（原始子集，来自仓库自带的思源黑体 / 思源宋体 / Newsreader 子集）
输出：
  static/fonts/<name>.<n>.woff2      每片一个字重切片
  templates/partials/fontface.html    带 unicode-range 的 @font-face 规则

字形按站点实际词频排序：第 0 片放 ASCII、标点和最常见的一批汉字，
越靠后的片越少出现在页面上。浏览器只会请求 range 命中的切片。

需要 fonttools + brotli：python -m pip install fonttools brotli
"""

from __future__ import annotations

import re
import shutil
import sys
from collections import Counter
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "fonts" / "src"
OUT = ROOT / "static" / "fonts"
PARTIAL = ROOT / "templates" / "partials" / "fontface.html"

# 每片放多少汉字（第 0 片额外含拉丁 / 标点）。合计覆盖源字体全部字形。
CJK_SLICE_SIZES = [48, 112, 160]
# unicode-range 合并缺口。必须为 0：缺口里往往就是别的切片用到的字，
# 合并会让浏览器把用不上的切片也拉下来。
MAX_RANGE_GAP = 0
FAMILIES = [
    # 文件名前缀, CSS 家族名, font-weight 描述, 是否保留拉丁字形
    # Newsreader 排在衬线的第一位，衬线族里的拉丁字形永远不会被用上，删掉省一截。
    ("NotoSansSC-400", "Noto Sans SC", "400 700", True),
    ("NotoSerifSC-400", "Noto Serif SC", "400", False),
    ("NotoSerifSC-700", "Noto Serif SC", "600 700", False),
    ("Newsreader-400", "Newsreader", "400", True),
    ("Newsreader-700", "Newsreader", "700", True),
]


def corpus() -> Counter[str]:
    """站点里会出现的中文，按字符计数。"""
    chars: Counter[str] = Counter()
    sources = list((ROOT / "content").rglob("*.md"))
    sources += list((ROOT / "templates").rglob("*.html"))
    sources += list((ROOT / "templates").rglob("*.xml"))
    sources.append(ROOT / "zola.toml")
    for path in sources:
        if path == PARTIAL:
            continue
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"```.*?```", " ", text, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\{\{.*?\}\}|\{%.*?%\}", " ", text)
        for ch in text:
            if "\u4e00" <= ch <= "\u9fff":
                chars[ch] += 1
    return chars


def is_latin(cp: int) -> bool:
    return (
        cp < 0x2E80
        or 0xFF00 <= cp <= 0xFFEF
        or 0x3000 <= cp <= 0x303F
        or 0x2000 <= cp <= 0x206F
    )


def drop_latin(cps: list[int]) -> list[int]:
    """衬线族去掉拉丁字母和数字：这些字由排在前面的 Newsreader 负责。"""
    keep = []
    for cp in cps:
        if cp >= 0x2E80 or 0x2000 <= cp <= 0x206F or cp == 0xB7:
            keep.append(cp)
    return keep


def slice_codepoints(cps: list[int], freq: Counter[str]) -> dict[int, list[int]]:
    """返回 {片号: 码点列表}。第 0 片 = 拉丁/标点 + 最高频汉字。"""
    latin = sorted(cp for cp in cps if is_latin(cp))
    cjk = [cp for cp in cps if not is_latin(cp)]
    cjk.sort(key=lambda cp: (-freq.get(chr(cp), 0), cp))

    slices: dict[int, list[int]] = {0: list(latin)}
    idx = 0
    remaining = list(cjk)
    for size in CJK_SLICE_SIZES:
        slices[0 if idx == 0 else idx] = slices.get(0 if idx == 0 else idx, [])
        batch, remaining = remaining[:size], remaining[size:]
        slices[idx].extend(batch)
        idx += 1
    if remaining:
        slices[idx] = remaining
    return slices


def to_unicode_range(cps: list[int], max_gap: int = MAX_RANGE_GAP) -> str:
    """压缩成 unicode-range。max_gap 是允许合并的缺口大小，默认 0 = 只并连续码点。"""
    cps = sorted(set(cps))
    ranges: list[list[int]] = [[cps[0], cps[0]]]
    for cp in cps[1:]:
        if cp - ranges[-1][1] - 1 <= max_gap:
            ranges[-1][1] = cp
        else:
            ranges.append([cp, cp])
    parts = []
    for lo, hi in ranges:
        parts.append(f"U+{lo:04X}-{hi:04X}" if hi > lo else f"U+{lo:04X}")
    return ",".join(parts)


def build_slices(src: Path, family: str, weight: str, freq: Counter[str], keep_latin: bool) -> list[tuple[Path, str]]:
    font = TTFont(src)
    cmap = font.getBestCmap()
    cps = sorted(cmap) if keep_latin else drop_latin(sorted(cmap))
    slices = slice_codepoints(cps, freq)
    rules: list[tuple[Path, str]] = []
    stem = src.stem
    for index in sorted(slices):
        chars = [cp for cp in slices[index] if cp in cmap]
        if not chars:
            continue
        options = subset.Options()
        options.flavor = "woff2"
        options.layout_features = ["*"]
        options.name_IDs = ["*"]
        options.notdef_outline = True
        options.recalc_bounds = True
        options.drop_tables = []
        font = TTFont(src)
        font.recalcTimestamp = False  # 不更新 head.modified，保证同样的输入出同样的字节
        subsetter = subset.Subsetter(options=options)
        subsetter.populate(unicodes=chars)
        subsetter.subset(font)
        dest = OUT / f"{stem}.{index}.woff2"
        font.save(dest)
        font.close()
        rules.append((dest, to_unicode_range(chars)))
    return rules


def main() -> None:
    if not SRC.exists():
        sys.exit(f"缺少字体源目录：{SRC}")
    OUT.mkdir(parents=True, exist_ok=True)
    PARTIAL.parent.mkdir(parents=True, exist_ok=True)

    freq = corpus()
    print(f"站点汉字样本 {len(freq)} 个，出现 {sum(freq.values())} 次")

    for old in OUT.glob("*.woff2"):
        old.unlink()

    blocks: list[str] = []
    for stem, family, weight, keep_latin in FAMILIES:
        src = SRC / f"{stem}.woff2"
        if not src.exists():
            sys.exit(f"缺少字体：{src}")
        rules = build_slices(src, family, weight, freq, keep_latin)
        total = sum(p.stat().st_size for p, _ in rules)
        print(f"{family} {weight:8s} {len(rules)} 片 {total // 1024}K")
        for dest, urange in rules:
            blocks.append(
                "@font-face{font-family:\"%s\";src:url(/fonts/%s)format(\"woff2\");"
                "font-weight:%s;font-style:normal;font-display:swap;unicode-range:%s}"
                % (family, dest.name, weight, urange)
            )

    PARTIAL.write_text("\n".join(blocks) + "\n", encoding="utf-8", newline="\n")
    print(f"写出 {PARTIAL.relative_to(ROOT)}（{len(blocks)} 条 @font-face）")


if __name__ == "__main__":
    main()
