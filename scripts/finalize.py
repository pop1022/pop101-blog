#!/usr/bin/env python3
"""百分号编码 HTML 里的非 ASCII 链接，并写出与 robots.txt 一致的 sitemap。"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BASE = "https://pop101.top"

ATTR = re.compile(
    r"""\b(href|src|content|poster)=(")([^"]*)"|"""
    r"""\b(href|src|content|poster)=(')([^']*)'"""
)


def encode_url(url: str) -> str:
    if url.startswith(("mailto:", "data:", "javascript:", "#")):
        return url
    parts = urlsplit(url)
    if not parts.path:
        return url
    path = quote(unquote(parts.path), safe="/")
    return urlunsplit((parts.scheme, parts.netloc, path, parts.query, parts.fragment))


def rewrite_attrs(html: str) -> str:
    def repl(match: re.Match[str]) -> str:
        if match.group(1):
            name, quote_char, value = match.group(1), match.group(2), match.group(3)
        else:
            name, quote_char, value = match.group(4), match.group(5), match.group(6)
        if name == "content" and not (
            value.startswith("http://")
            or value.startswith("https://")
            or value.startswith("/")
        ):
            return match.group(0)
        return f"{name}={quote_char}{encode_url(value)}{quote_char}"

    return ATTR.sub(repl, html)


def page_paths() -> list[tuple[str, str]]:
    """返回 (loc, lastmod)。lastmod 取自页面自己的 article 元信息，没有就留空。"""
    found: list[tuple[str, str]] = []
    for html in DIST.rglob("index.html"):
        rel = html.relative_to(DIST).as_posix()
        if rel.startswith("pagefind/"):
            continue
        if rel == "index.html":
            url = "/"
        else:
            url = "/" + rel[: -len("index.html")]
        text = html.read_text(encoding="utf-8")
        lastmod = ""
        for key in ("article:modified_time", "article:published_time"):
            # minify_html 会把属性改写成 content=2026-12-05T... property=article:xxx
            for tag in re.findall(r"<meta[^>]*?%s[^>]*>" % re.escape(key), text):
                stamp = re.search(r'content=["\']?(\d{4}-\d{2}-\d{2})', tag)
                if stamp:
                    lastmod = stamp.group(1)
                    break
            if lastmod:
                break
        found.append((BASE + quote(url, safe="/"), lastmod))
    return sorted(found)


def write_sitemaps(entries: list[tuple[str, str]]) -> None:
    urls = []
    for loc, lastmod in entries:
        extra = f"<lastmod>{lastmod}</lastmod>" if lastmod else ""
        urls.append(f"<url><loc>{loc}</loc>{extra}</url>")
    urlset = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1" '
        'xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">'
        + "".join(urls)
        + "</urlset>"
    )
    index = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"<sitemap><loc>{BASE}/sitemap-0.xml</loc></sitemap>"
        "</sitemapindex>"
    )
    (DIST / "sitemap-0.xml").write_text(urlset, encoding="utf-8", newline="\n")
    (DIST / "sitemap-index.xml").write_text(index, encoding="utf-8", newline="\n")


def fix_rss_dates() -> None:
    rss = DIST / "rss.xml"
    if not rss.exists():
        return

    def repl(match: re.Match[str]) -> str:
        day = datetime.strptime(match.group(1)[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return f"<pubDate>{day.strftime('%a, %d %b %Y 00:00:00 GMT')}</pubDate>"

    text = rss.read_text(encoding="utf-8")
    rss.write_text(
        re.sub(r"<pubDate>(\d{4}-\d{2}-\d{2})[^<]*</pubDate>", repl, text),
        encoding="utf-8",
    )


CSS_LINK = re.compile(r'<link[^>]*href=["\']?/css/site\.css["\']?[^>]*>')


def inline_css(html: str) -> str:
    """把 /css/site.css 内联进页面，省掉首屏一次往返。"""
    if not CSS_LINK.search(html):
        return html
    css = (DIST / "css" / "site.css").read_text(encoding="utf-8")
    css = css.replace("</style", "<\\/style")
    return CSS_LINK.sub(lambda _: f"<style>{css}</style>", html, count=1)


def main() -> None:
    for html in DIST.rglob("*.html"):
        if "pagefind" in html.parts:
            continue
        updated = inline_css(rewrite_attrs(html.read_text(encoding="utf-8")))
        html.write_text(updated, encoding="utf-8")
    entries = page_paths()
    write_sitemaps(entries)
    fix_rss_dates()
    print(f"sitemap {len(entries)} urls")


if __name__ == "__main__":
    main()
