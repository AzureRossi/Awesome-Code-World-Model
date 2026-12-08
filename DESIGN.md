# Design system

Awesome Code World Model 以论文清单为核心。结构与阅读密度参考 [Awesome Interactive World Model](https://easontut.github.io/Awesome-Interactive-World-Model/) 及其 [README](https://github.com/EasonTuT/Awesome-Interactive-World-Model)。研究内容保持英文，论文与分类数据保持原样。

## 页面结构

居中项目名和两行介绍，随后是搜索框、常用标签、分类下拉框与论文列表。搜索区域随滚动固定；宽屏右侧显示月份导航，窄屏隐藏。详情、对比与引用放在条目底部，避免影响连续阅读。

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

亮粉用于强调，不大面积铺底。亮粉按钮配藏青文字；浅底链接采用深粉，深色页头采用浅粉，保持文字对比度。深色主题使用藏青层次，提供 System / Light / Dark 偏好。

标题和正文采用系统无衬线字体；代码采用系统等宽字体，无运行时字体下载。桌面标题 32px、条目标题 17px、摘要 13px；手机标题 24px、条目标题 16px。清单最大宽度 960px，使用细边框、小圆角和轻阴影。条目摘要最多显示两行，完整摘要可在详情中阅读。

## 维护边界

- `docs/index.template.html` 生成 `site/index.html` 和 `site/papers.html`。
- `site/app.js` 管理查询、筛选、五种视图、详情、引用和对比。
- `site/identity.css` 定义清单与文档的字型、主题和间距，覆盖公共基础样式。
- `site/icon.svg`、`site/banner.svg` 与 `site/browse.svg` 分别提供图标、README 研究图和浏览按钮。
- `docs/README.template.md` 定义仓库说明结构，文献条目从 `data/` 生成。

运行 `python3 scripts/build.py` 同步生成结果；文献核验日期继续使用数据中的记录，不因界面更新而改变。验收覆盖查询语法、分类筛选、链接、详情、深浅主题与 320–1440px 布局。
