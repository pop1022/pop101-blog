.PHONY: build build-win fonts preview audit

build:
	bash scripts/build.sh

build-win:
	powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build.ps1

fonts:
	python3 scripts/split_fonts.py

preview:
	python3 -m http.server 8741 --directory dist --bind 0.0.0.0

# 改了文章或样式后重跑验收：内链、旧 URL、搜索索引
audit:
	python3 scripts/check_links.py
