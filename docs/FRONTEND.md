# Web 前端维护

项目采用纯静态 HTML、CSS、JavaScript；Python 构建使用 Jinja2、PyYAML 和 JSON Schema。

## 页面分工

- templates/index.html.j2 同时生成 dist/index.html 与 dist/papers.html，两个入口都是论文清单。
- site/app.js 提供搜索、自动补全、标签和分类筛选、六种视图（含 Dataset 比较）、详情、引用、对比及查询历史，以及当前筛选的 BibTeX / CSV 导出。
- site/style.css 提供共享配色、文档页与基本控件样式，site/home.css 提供清单页面样式。
- site/icon.svg 是清单图标，site/browse.svg 是 README 浏览按钮，site/banner.svg 保留原版研究图。
- DESIGN.md 定义当前设计；网页版本为 dist/design.html。

清单页不含视频、官网展示分区或运行时字体请求；README 研究图的像素字体嵌入 SVG 内，无外部依赖。

## 内容与链接

清单加载本地 catalog.js，可从 file:// 打开。JavaScript 关闭时，页面提供静态 README 和 JSON 入口。README 保留完整条目，不依赖前端筛选。

两个清单入口都支持查询参数、论文详情链接和阅读路径。顶部导航统一至 index.html；papers.html 保留兼容入口。阅读路径中的“全部路径”链接指向 README 的阅读指南。data/site.json 的 repository 用于默认构建链接；部署可用 --repository OWNER/REPO 覆盖。


阅读路径直接呈现在筛选区。Public data 依据可选 datasets 中明确的 public 访问状态筛选，data:yes 则依据已索引的数据链接。Dataset 视图对比记录、来源、公开程度与规模；未核实的字段显示未确认。Most starred 按论文关联仓库的最高已知 Star 数排序，未知排在最后。

发布时 build.py --github-stars 使用一次 GitHub GraphQL 请求获取全部索引仓库的 Star 数，写入 dist/papers.json 与 dist/catalog.js。无 token 或失败时仍可构建，未知数据不显示数字。Venue/Oral/HF Daily 徽标来自 YAML 中带核验 URL 的 publication.badges。

## 验证

```bash
python scripts/build.py --check-data
python scripts/build.py --out dist
python scripts/build.py --check-repo
pytest -v
node --check site/app.js
node --test tests/home.test.cjs
python -m http.server 8000 --directory dist
```

安装 requirements-dev.txt 和 Chromium（python -m playwright install chromium）后，pytest 的浏览器验收检查检索、历史、视图、详情、引用、对比、筛选导出、资源加载、无脚本入口及移动端宽度。截图和报告写入 Git 忽略的 test-results/。
