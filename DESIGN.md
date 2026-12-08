# Design system

Awesome Code World Model 以论文清单为核心。结构与阅读密度参考 [Awesome Interactive World Model](https://easontut.github.io/Awesome-Interactive-World-Model/) 及其 [README](https://github.com/EasonTuT/Awesome-Interactive-World-Model)。研究内容保持英文，论文与分类数据保持原样。

## 页面结构

页头为浅色居中布局：顶部细导航（品牌、README、Benchmarks、Taxonomy、Contribute、GitHub），其下依次是 logo、收录说明、项目名（“Code World Model”带粉色记号笔底纹）、两行介绍、Star on GitHub 与 Read the overview 两个按钮，以及收录规模四项数字。背景使用淡点阵，宽屏两侧放置立方体、`</>`、轨道球与 `{ }` 线稿作为 logo 元素，窄于 1100px 时隐藏。

搜索区为浅色半透明吸顶条：居中搜索框（命令式查询、`?` 语法帮助、More filters），下方一行为 Direction 分段控件、Representative / Public code 勾选开关与 Category 下拉框；手机上这一行横向滑动。宽屏左侧为月份时间轴，右侧为连续论文列表，条目以细线分隔；列表末尾为投稿与 Star 号召。详情、对比与引用放在条目底部，避免影响连续阅读。

首页与 `papers.html` 使用同一模板。README 沿用用户指定原工程的研究图、更新区、资源标记和双栏分类目录，研究图与浏览按钮同步使用藏青、白色和亮粉。网页仍为论文清单。

## 配色与字型

配色采用参考图中的藏青、白色与亮粉。

| 用途 | 颜色 |
| --- | --- |
| 页头、主要文字 | `#0F183D` |
| 卡片与页头文字 | `#FFFFFF` |
| 页面浅背景 | `#F6F7FB` |
| 分隔线 | `#DDE2EE` |
| 辅助文字 | `#5D657C` |
| 主按钮、强调线与代表作标记 | `#FF3D8B` |
| 白底链接文字 | `#B31355` |

亮粉用于强调，不大面积铺底。亮粉按钮配藏青文字；浅底链接采用深粉。藏青只用于选中态、弹窗标题栏、对比托盘与列表末尾的号召区块。全站只提供浅色主题，不再提供深色模式与主题切换。

首页使用本地打包的 Manrope（`site/fonts/`），文档页使用系统无衬线字体；代码采用等宽字体。桌面标题 36–56px、条目标题 17.5px、摘要 14.5px；手机标题 32px、条目标题 16px。内容最大宽度 1160px，使用细边框、14px 圆角，不使用悬浮阴影。条目摘要最多显示两行，完整摘要可在详情中阅读。

## 维护边界

- `docs/index.template.html` 生成 `site/index.html` 和 `site/papers.html`。
- `site/app.js` 管理查询、筛选、五种视图、详情、引用和对比。
- `site/identity.css` 定义全站配色令牌与文档页样式；`site/home.css` 定义首页清单的全部样式。
- `site/icon.svg`、`site/banner.svg` 与 `site/browse.svg` 分别提供图标、README 研究图和浏览按钮。
- `docs/README.template.md` 定义仓库说明结构，文献条目从 `data/` 生成。

运行 `python3 scripts/build.py` 同步生成结果；文献核验日期继续使用数据中的记录，不因界面更新而改变。验收覆盖查询语法、分类筛选、链接、详情、浅色主题与 320–1440px 布局。
