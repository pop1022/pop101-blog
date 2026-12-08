# pop101

个人技术博客。用 Zola 0.23（Rust）从 Astro 7 改写，外观对齐 Frosti 双栏和 Dante 暖陶土色（`#9C4221`）。构建结果在 `dist/`，并带 Pagefind 搜索索引。

## 构建

```bash
make build          # Linux / macOS / WSL
make build-win      # Windows（powershell 跑 scripts/build.ps1）
```

两条命令等价，都会：

1. 准备 Zola 0.23.6 和 Pagefind 1.6 Extended（没有的话下载到 `tools/bin/`）
2. `scripts/normalize_content.py` 修掉网页后台写出来的 `extra: null` / `tags: null`（Zola 不收 null）
3. `scripts/split_fonts.py` 把字体按站内用字切片，生成带 `unicode-range` 的 `templates/partials/fontface.html`
4. 用思源宋体子集生成 `/open-graph/*.png`
5. `zola build`（开了 `minify_html`），输出到 `dist/`
6. 构建后再按产物补齐 OG 图并删掉没人引用的旧图（Zola 会把中文标题转成拼音路径，名字对不上时这一步兜住）
7. `scripts/finalize.py`：内联 CSS、百分号编码中文链接、写 `sitemap-index.xml` / `sitemap-0.xml`（博客文章带 `lastmod`）、修 RSS 日期
8. `pagefind --site dist`
9. `scripts/check_links.py`：内部链接、旧 URL、内联 CSS 里的字体地址、og:image 是否缺图、Pagefind 中文索引全查一遍

依赖 Python 3 + Pillow + fonttools（含 brotli）。缺依赖时脚本会尝试 `pip install --user`。

`scripts/build.ps1` 全 ASCII，不带 BOM，Windows PowerShell 5.1 直接能跑；改它的时候别加中文，否则容易因为编码把解析器搞崩。

## 预览

搜索只在构建后的静态文件里可用。

```bash
make preview
```

浏览器打开 <http://127.0.0.1:8741>。点顶栏搜索按钮，或按 `Ctrl K` / `/`，会懒加载 Pagefind 并打开弹窗。

## 写一篇新文章

在 `content/posts/` 新建 Markdown，文件名就是 URL（`content/posts/my-note.md` → `/posts/my-note/`）：

```yaml
---
title: 标题
description: 摘要。列表卡片、SEO 和 OG 图都会用它。
date: 2026-12-07
updated: 2026-12-08
draft: false
taxonomies:
  tags:
    - 示例
  categories:
    - 随笔
extra:
  cover: /images/cover.jpg
---

正文。
```

字段和原来的 Astro 文章对应关系：

| Astro | Zola |
| --- | --- |
| `pubDate` | `date` |
| `updatedDate` | `updated`（可选） |
| `category` | `taxonomies.categories`，只放一项；不写则显示「未分类」 |
| `tags` | `taxonomies.tags` |
| `cover` | `extra.cover`，图片放在 `static/`，值写成站点路径 |
| `draft` | `draft` |

`draft: true` 默认不会进入 `dist/`。改完再跑一次 `make build`。

新文章里出现生僻字时，跑一次 `make fonts` 重建字体切片；没重建也不会乱码，会回退到系统字体。

### 文件名和网址

文件名就是网址，Zola 会按拼音转写中文：

| 文件名 | 网址 |
| --- | --- |
| `hello-pop101.md` | `/posts/hello-pop101/` |
| `你好.md` | `/posts/ni-hao/` |
| `2026-12-08-考研计划.md` | `/posts/2026-12-08-kao-yan-ji-hua/` |

所以后台里「正文」那个文件名字段用中文没关系，网址会自动变成拼音，不会出现一长串 `%E4%BD%A0`。OG 图跟着真实网址走，构建时会自动补齐，不用手管。

## 网页后台（不装编辑器也能写）

`static/admin/` 里是 Sveltia CMS。它没有服务端，浏览器直接调 GitHub API 把文章 commit 进仓库，所以**前提是仓库已经在 GitHub 上，分支叫 `main`**。

1. 改 `static/admin/config.yml` 里的 `repo:`，填你自己的仓库（现在写的是占位 `pop1022/pop101-blog`）
2. `make build` 再部署一次，让 `/admin/` 上线
3. 打开 `https://pop101.top/admin/`，登录方式选 **Access Token**
4. 去 GitHub 设置 → Developer settings → Fine-grained tokens 建一个：只授权这一个仓库，权限只要 **Contents: Read and write**
5. 把 token 贴进去，就能像 WordPress 一样写文章、传封面图、存草稿

保存后内容在仓库里变了一次 commit，但**站点不会自己变**，还要构建一次再部署（或者开下面的自动发布）。

## 自动发布（可选）

`.github/workflows/deploy.yml` 已经写好了：main 有提交就构建并发布到 EdgeOne。用之前在仓库里加一个 secret：

- `EDGEONE_TOKEN`：腾讯云 EdgeOne 控制台的 API Token，`edgeone login -t <token>` 用的就是它

不想用就把这个文件删掉，本机构建 + 手动 deploy 一样能发。

## 改页面内容，改哪个文件

| 想改的东西 | 改这里 |
| --- | --- |
| 站名、站点描述、作者、首页标语、个人简介、关于页四条要点、页脚、邮箱、GitHub 链接 | `zola.toml` 的 `[extra]` |
| 首页结构（横幅、左文章流、右个人卡片） | `templates/index.html` |
| 关于页大标题、头像方块、页面结构 | `content/about.md` + `templates/about.html` |
| 归档页 | `content/archive.md` + `templates/archive.html` |
| 顶栏（导航、搜索、深浅色） | `templates/partials/header.html` |
| 页脚 | `templates/partials/footer.html` |
| 文章卡片、标签胶囊、日期这些零件 | `templates/macros.html` |
| 颜色、圆角、字号、行宽 | `static/css/site.css` 里的 `:root` 变量（深色在 `.dark` 那段） |
| 深浅色切换、阅读进度、搜索、移动端导航 | `static/js/site.js` |
| 一篇文章 | `content/posts/<slug>.md` |
| 404、RSS、sitemap | `templates/404.html`、`templates/rss.xml`、`scripts/finalize.py` |

改完都要 `make build`，本地 `make preview` 看效果，`python3 scripts/check_links.py` 过一遍链接。

## 部署

站点域名没有 ICP 备案，必须走海外节点。不要在没有凭证的环境里执行：

```bash
edgeone makers deploy dist -n pop101-blog -a overseas -e production --skip-ai-gateway-sync --json
```

`static/edgeone.json` 会被复制到 `dist/`，交给 EdgeOne 决定响应头和边缘缓存：字体 / OG 图缓存 30 天，`/js` 缓存 1 天，Pagefind 资源缓存 1 年，HTML 仍然每次校验。改完这个文件要重新部署才生效。

## 字体

`fonts/src/` 是原始子集：Newsreader、Noto Serif SC（思源宋体）、Noto Sans SC（思源黑体）。许可证在 `fonts/LICENSES/`。

`static/fonts/` 是构建产物，每族按词频切成 4 片，每片一个 `unicode-range`：

- `.0` 片：拉丁、标点 + 站内最高频的 48 个汉字，首屏基本只用这一片
- `.1` / `.2` 片：次高频的汉字
- `.3` 片：站内没用到的字形，浏览器永远不会请求

衬线族（Noto Serif SC）不再带拉丁字形，那部分交给排在字体栈第一位的 Newsreader。改了文章想让切片跟着更新，跑 `make fonts`（或直接 `make build`）。

OG 图使用 `fonts/og/NotoSerifSC-subset.ttf`（家族名 Noto Serif SC）。
