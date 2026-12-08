#!/usr/bin/env python3
"""把网页后台写出来的 null 字段修成 Zola 能吃的形状。

Sveltia CMS 存空的对象字段时会写成 `extra: null`，Zola 的 front matter 解析器
认为 `extra` 必须是表，直接报错。这里在构建前做一次就地修正，代价极小。

只动这几种“空值”写法，其他内容一个字都不碰：
  extra: null        -> extra: {}
  extra:             -> extra: {}     （且下一行不是缩进行）
  taxonomies: null   -> taxonomies: {}
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"

NULLABLE = ["extra", "taxonomies"]

NULL_RE = {key: re.compile(rf"^{key}:[ \t]*null[ \t]*$", re.M) for key in NULLABLE}
# 只有“下一个非空行不是缩进”才算空表；有缩进子项的是正常写法，不能碰
EMPTY_RE = {key: re.compile(rf"^{key}:[ \t]*$(?=\n(?:[ \t]*\n)*(?![\t ]))", re.M) for key in NULLABLE}

# 分类和标签必须是数组，写成 null 一样会被 Zola 拒绝
LIST_NULL_RE = re.compile(r"^(\s*)(tags|categories):[ \t]*null[ \t]*$", re.M)


def normalize(text: str) -> tuple[str, list[str]]:
    if not text.startswith("---"):
        return text, []
    parts = text.split("---", 2)
    if len(parts) < 3:
        return text, []
    head = parts[1]
    changed: list[str] = []
    for key in NULLABLE:
        head, n1 = NULL_RE[key].subn(f"{key}: {{}}", head)
        head, n2 = EMPTY_RE[key].subn(f"{key}: {{}}", head)
        if n1 or n2:
            changed.append(f"{key} x{n1 + n2}")
    head, n3 = LIST_NULL_RE.subn(lambda m: f"{m.group(1)}{m.group(2)}: []", head)
    if n3:
        changed.append(f"tags/categories x{n3}")
    if not changed:
        return text, []
    return "---".join([parts[0], head, parts[2]]), changed


def main() -> None:
    fixed = 0
    for path in sorted(CONTENT.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        updated, changed = normalize(text)
        if updated == text:
            continue
        path.write_text(updated, encoding="utf-8", newline="\n")
        fixed += 1
        print(f"修正 {path.relative_to(ROOT)}：{', '.join(changed)}")
    print("front matter 检查完成" + (f"，修了 {fixed} 个文件" if fixed else ""))


if __name__ == "__main__":
    main()
