# Web 前端维护

项目采用纯静态 HTML、CSS、JavaScript；构建只依赖 Python 标准库。

## 页面分工

- `docs/index.template.html` 同时生成 `site/index.html` 与 `site/papers.html`，两个入口都是论文清单。
- `site/app.js` 提供搜索、自动补全、标签和分类筛选、五种视图、详情、引用、对比及查询历史。
- `site/style.css`、`site/theme.css`、`site/home.css` 提供基础布局与控件；最后加载的 `site/identity.css` 统一藏青、白色、亮粉与系统字体。
- `site/theme.js` 管理 System / Light / Dark 偏好。
- `site/icon.svg` 是清单图标，`site/browse.svg` 是 README 浏览按钮，`site/banner.svg` 保留原版研究图并同步主题颜色。
- `DESIGN.md` 定义当前设计；网页版本为 `site/design.html`。

清单页不含视频、官网展示分区或运行时字体请求；README 研究图的像素字体嵌入 SVG 内，无外部依赖。`site/pages.css` 和本地字体留存供历史样式参考，当前入口不使用它们。

## 内容与链接

清单加载本地 `catalog.js`，可从 `file://` 打开。JavaScript 关闭时，页面提供静态 README 和 CSV 入口。README 保留完整条目，不依赖前端筛选。

两个清单入口都支持查询参数、论文详情链接和阅读路径。阅读路径中的“全部路径”链接指向 README 的阅读指南。`data/site.json` 的 `repository` 用于默认构建链接；部署可用 `--repository OWNER/REPO` 覆盖。

## 验证

```bash
python3 scripts/build.py
python3 scripts/build.py --check
python3 -m unittest discover -s tests -v
node --check site/app.js
node --check site/theme.js
node --test tests/home.test.cjs
python3 -m http.server 8000 --directory site
```

浏览器验收需要单独安装 Playwright 及 Chromium，站点本身不依赖它们：

```bash
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/browser_home.py
python3 tests/browser_smoke.py
```

可用 `CWM_TEST_URL` 指定本地服务，用 `CWM_BROWSER_PATH` 指定浏览器。`browser_home.py` 检查完整检索、历史、五视图、详情、引用、对比及主题；`browser_smoke.py` 检查清单入口、分类选择、手机导航、文档、资源加载、无脚本入口及宽度适配。截图和报告写入 Git 忽略的 `test-results/`。`tests/legacy/` 保存旧界面测试，不作为当前验收入口。
