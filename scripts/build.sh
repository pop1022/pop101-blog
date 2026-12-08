#!/usr/bin/env bash
# 一次构建：字体切片、OG 图、Zola、sitemap、Pagefind 1.6 Extended、内部链接检查。
# 产物在 dist/，可直接交给 EdgeOne。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p tools/bin static/open-graph

fetch_bin() {
  local url="$1" binname="$2" dest="$3"
  if [[ -x "$dest" ]]; then
    return
  fi
  if [[ -x "/tmp/tools/$binname" ]]; then
    cp "/tmp/tools/$binname" "$dest"
    chmod +x "$dest"
    return
  fi
  local tmp
  tmp="$(mktemp -d)"
  echo "下载 $binname"
  curl -fsSL "$url" | tar -xz -C "$tmp"
  local found
  found="$(find "$tmp" -type f -name "$binname" | head -n 1)"
  if [[ -z "$found" ]]; then
    echo "压缩包里没有 $binname" >&2
    exit 1
  fi
  cp "$found" "$dest"
  chmod +x "$dest"
  rm -rf "$tmp"
}

fetch_bin \
  "https://github.com/getzola/zola/releases/download/v0.23.6/zola-v0.23.6-x86_64-unknown-linux-gnu.tar.gz" \
  zola \
  "$ROOT/tools/bin/zola"

fetch_bin \
  "https://github.com/CloudCannon/pagefind/releases/download/v1.6.0/pagefind_extended-v1.6.0-x86_64-unknown-linux-musl.tar.gz" \
  pagefind_extended \
  "$ROOT/tools/bin/pagefind"

# 字体切片和 OG 图都要 Python。缺依赖时自动装到用户目录。
ensure_module() {
  local module="$1" package="$2"
  if ! python3 -c "import $module" 2>/dev/null; then
    echo "安装 $package"
    python3 -m pip install --user --quiet "$package"
  fi
}

ensure_module PIL pillow
ensure_module fontTools "fonttools[woff]"

python3 scripts/normalize_content.py
python3 scripts/split_fonts.py
python3 scripts/og_images.py
export LC_ALL=C
export LANG=C
"$ROOT/tools/bin/zola" build
python3 scripts/og_images.py --dist
python3 scripts/finalize.py
"$ROOT/tools/bin/pagefind" --site dist
python3 scripts/check_links.py
echo "构建完成：dist/"
