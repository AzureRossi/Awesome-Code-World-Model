# Web 前端维护

项目采用纯静态 HTML、CSS、JavaScript；Python 构建使用 Jinja2、PyYAML 和 JSON Schema。

## 页面分工

- templates/index.html.j2 同时生成 dist/index.html 与 dist/papers.html，两个入口都是论文清单。
- site/app.js 提供搜索、自动补全、标签和分类筛选、五种视图、详情、引用、对比及查询历史，以及当前筛选的 BibTeX / CSV 导出。
- site/style.css、site/home.css 提供基础布局与控件；最后加载的 site/identity.css 统一藏青、白色、亮粉与系统字体。
- site/icon.svg 是清单图标，site/browse.svg 是 README 浏览按钮，site/banner.svg 保留原版研究图。
- DESIGN.md 定义当前设计；网页版本为 dist/design.html。

清单页不含视频、官网展示分区或运行时字体请求；README 研究图的像素字体嵌入 SVG 内，无外部依赖。

## 内容与链接

清单加载本地 catalog.js，可从 file:// 打开。JavaScript 关闭时，页面提供静态 README 和 JSON 入口。README 保留完整条目，不依赖前端筛选。

两个清单入口都支持查询参数、论文详情链接和阅读路径。阅读路径中的“全部路径”链接指向 README 的阅读指南。data/site.json 的 repository 用于默认构建链接；部署可用 --repository OWNER/REPO 覆盖。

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
