#!/usr/bin/env python3
"""检查 dist 内部链接，并确认旧站点 URL 都还在。"""

from __future__ import annotations

import gzip
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

REQUIRED = [
    "/",
    "/about/",
    "/archive/",
    "/categories/",
    "/categories/%E9%9A%8F%E7%AC%94/",
    "/posts/hello-pop101/",
    "/tags/",
    "/tags/%E5%BC%80%E7%AB%99/",
    "/tags/pop101/",
    "/rss.xml",
    "/sitemap-index.xml",
    "/sitemap-0.xml",
    "/favicon.svg",
    "/robots.txt",
    "/open-graph/default.png",
    "/open-graph/hello-pop101.png",
    "/404.html",
    "/js/site.js",
    "/site.webmanifest",
    "/admin/index.html",
    "/admin/config.yml",
    "/fonts/Newsreader-400.0.woff2",
    "/fonts/Newsreader-700.0.woff2",
    "/fonts/NotoSansSC-400.0.woff2",
    "/fonts/NotoSerifSC-400.0.woff2",
    "/fonts/NotoSerifSC-700.0.woff2",
    "/pagefind/pagefind.js",
    "/pagefind/pagefind-component-ui.js",
    "/pagefind/pagefind-component-ui.css",
]


def resolve(path: str) -> Path:
    path = unquote(urlsplit(path).path)
    if path.endswith("/"):
        return DIST / path.lstrip("/") / "index.html"
    return DIST / path.lstrip("/")


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.found: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if key in {"href", "src"} and value:
                self.found.append(value)


def is_internal(url: str) -> bool:
    if url.startswith(("#", "mailto:", "javascript:", "data:")):
        return False
    if url.startswith(("http://", "https://")):
        host = urlsplit(url).netloc
        return host in {"pop101.top", "www.pop101.top"}
    return True


def normalize(url: str, page: Path) -> str:
    if url.startswith(("http://", "https://")):
        return urlsplit(url).path or "/"
    if url.startswith("/"):
        return urlsplit(url).path or "/"
    parent = page.parent
    joined = (parent / url).resolve()
    rel = joined.relative_to(DIST.resolve())
    path = "/" + rel.as_posix()
    return path


def main() -> None:
    missing: list[str] = []
    for url in REQUIRED:
        if not resolve(url).is_file():
            missing.append(f"缺少旧 URL：{url}")

    robots = (DIST / "robots.txt").read_text(encoding="utf-8")
    if "Sitemap: https://pop101.top/sitemap-index.xml" not in robots:
        missing.append("robots.txt 没有指向 sitemap-index.xml")

    rss = (DIST / "rss.xml").read_text(encoding="utf-8")
    for needle in (
        "<title>你好，这里是 pop101</title>",
        "<link>https://pop101.top/posts/hello-pop101/</link>",
        "<category>随笔</category>",
        "<category>开站</category>",
        "<category>pop101</category>",
        "<pubDate>Sat, 05 Dec 2026 00:00:00 GMT</pubDate>",
        "<author>pop101</author>",
    ):
        if needle not in rss:
            missing.append(f"RSS 缺少：{needle}")

    sitemap = (DIST / "sitemap-0.xml").read_text(encoding="utf-8")
    for url in REQUIRED:
        if url.startswith("/pagefind") or url in {
            "/rss.xml",
            "/sitemap-index.xml",
            "/sitemap-0.xml",
            "/favicon.svg",
            "/robots.txt",
            "/site.webmanifest",
            "/admin/index.html",
            "/admin/config.yml",
            "/404.html",
            "/css/site.css",
            "/js/site.js",
            "/open-graph/default.png",
            "/open-graph/hello-pop101.png",
        } or url.startswith("/fonts/"):
            continue
        loc = "https://pop101.top" + ("" if url == "/" else url)
        if url == "/":
            loc = "https://pop101.top/"
        if f"<loc>{loc}</loc>" not in sitemap:
            missing.append(f"sitemap 缺少：{loc}")

    broken: list[str] = []
    for html in DIST.rglob("*.html"):
        if "pagefind" in html.parts:
            continue
        parser = Links()
        parser.feed(html.read_text(encoding="utf-8"))
        for url in parser.found:
            if not is_internal(url):
                continue
            path = normalize(url, html)
            if path.endswith("/pagefind/") or not path:
                continue
            target = resolve(path)
            if not target.is_file():
                broken.append(f"{html.relative_to(DIST)} -> {url}")

    # 内联 CSS 里的 url(...) 同样要能打开：@font-face 切片就在内联样式里
    for html in DIST.rglob("*.html"):
        if "pagefind" in html.parts:
            continue
        for url in re.findall(r"url\((/[^)\"']+)\)", html.read_text(encoding="utf-8")):
            if not resolve(url.split("?")[0].split("#")[0]).is_file():
                broken.append(f"{html.relative_to(DIST)} css -> {url}")

    # og:image 指向的文件必须真的存在：Zola 会按 slugify 改写页面路径，名字很容易对不上
    for html in DIST.rglob("*.html"):
        if "pagefind" in html.parts:
            continue
        text = html.read_text(encoding="utf-8")
        for tag in re.findall(r"<meta[^>]*og:image[^>]*>", text):
            match = re.search(r'content=["\']?([^"\'>\s]+)', tag)
            if not match:
                continue
            url = match.group(1)
            path = urlsplit(url).path if "://" in url else url
            if path.startswith("/open-graph/") and not resolve(path).is_file():
                broken.append(f"{html.relative_to(DIST)} og:image 缺图 -> {url}")

    indexed = False
    for fragment in (DIST / "pagefind").rglob("*"):
        if not fragment.is_file():
            continue
        raw = fragment.read_bytes()
        data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
        if "毕设".encode() in data:
            indexed = True
            break
    if not indexed:
        missing.append("Pagefind 索引里没有「毕设」，中文搜索不可用")

    if missing or broken:
        for line in missing + broken:
            print(line, file=sys.stderr)
        sys.exit(1)
    print(f"链接检查通过，{len(REQUIRED)} 个必要 URL 都在。")


if __name__ == "__main__":
    main()
