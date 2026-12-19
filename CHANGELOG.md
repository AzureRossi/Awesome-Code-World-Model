# 更新记录

## 2026-12-19

- 合并 Phase 1 和 Phase 2，保留最新 main 的 13 篇新增论文；本轮逐篇一手来源核对新增 14 篇，当前共 317 条、97 项具名基准。
- 更新 WorldRender 主数据集、Memory Benchmark 与受访问门槛限制的 LoRA，记录 WorldRender-Aux 待发布；补充 CoCode World Data、PrevisWorld 文本评测包与其他数据集元数据。
- 复核失效和改名链接，迁移已确认的新资源地址；保持访问未确认的代码或权重状态。


## 2026-12-08 · 文献补充与分类细化

- 新增 91 篇论文，170 → 261 条；基准协议 55 → 81 个。检索覆盖 2026-11-20 至 2026-12-08，记录见 archive/research-logs 分支的 research/2026-12-08/。
- 用户点名的 CodingDINO、PrevisWorld 🌟、ProxyGenBench、FrontierVideo、CineCoder、CodeArtist、Code2RSI 均已收录，WorldRender 🌟 作为数据集与渲染代表作收录；WorldDraft、CodeReel、Spoken World、PhysOPSD、MAVE 复核了分类。
- 分类由 12 类细化为 19 类，原有类别 ID、锚点和代表作保留。新增 Code as supervision（PhysOPSD 🌟）、Appearance memory & revisits、Code-directed video & previs、Game & interactive world authoring、Scientific & engineering simulation、Real-to-sim & system identification、Surveys & overviews；49 条旧记录按研究瓶颈调整了主分类、6 条仅补充交叉类别，其余字段不变。MAVE 标为代表作。
- 新增两条阅读路径：Code as teacher，From previs to pixels and back。
- 复核全部 261 条：交叉分类由 137 处收紧到真正两属的 51 处，README 在两个类别中都列出这些论文；49 篇 benchmark 论文另在 Benchmarks & Evaluation 区按任务组完整列出，例如 PrevisWorld。Ref-Renderer 改为主分类渲染，Gradient-Aware CFD 改归 real-to-sim。
- 数据集单独成区：新增 📦 Datasets & Corpora，7 篇数据集论文完整列出，例如 WorldRender 🌟、RFW-S、3DCodeVerse；方法论文附带的数据集按名称链接。原基础设施区改名为 Harnesses & Streaming Systems。
- 新增 13 个代表作 🌟（共 25 个）：用户指定 Code World Model 2.0、AnyGameRenderer、SolarRenderer、Matrix-Game 4.0、StreamRender-H3；另补充 Programmable World Model、Eidetic CWM、CEGame-Bench、SceneCraft、BlenderGym、BVB、Video2World 与 Code World Models 综述。
- Hugging Face 本轮无法访问，HF 数据集与权重链接未收录；GitHub API 受未认证限额影响，部分无资源条目仅核对了 arXiv 页面。

## 2026-11-24 · 文献研究补充

- 新增 109 篇论文和 Spoken World 项目，60 → 170 条；基准索引增至 55 个协议。
- 覆盖 CWM 2.0、Game2Player、CodeReel、PhysOPSD、GTAGym、WorldDraft、Wizard 等；WorldStream 升级论文记录，3DCodeVerse 修正官方资源。
- 保持原分类、domain 与网页配色，恢复 README 的代表作/资源图例、News 和分类导航图标。
- 附一手来源、检索记录、候选决定及发布状态说明，明确摘要/章节阅读范围与 HF 访问限制。


## 2026-11-24 · 最终版

- 保留清单布局，将网页配色调整为藏青 `#0F183D`、白色 `#FFFFFF` 与亮粉 `#FF3D8B`。
- README 沿用原工程的研究图、更新区、资源状态和双栏分类导航，微调图标、排版与链接。
- README 研究图与浏览按钮同步新配色；近期论文按首次发表日期排序。
- 60 条研究记录、分类定义与来源核验日期保持不变。

## 2026-11-23 · 清单版

- 参照 Awesome Interactive World Model，以居中标题、搜索分类、论文清单和月份导航组织首页。
- 使用奶油白、墨黑和少量焦橙；采用系统字体与紧凑的文献卡片。
- README 改为简短介绍、近期论文、分类目录和完整条目，保留所有文献数据与来源。
- 首页与 `papers.html` 共享清单模板；保留五种视图、筛选、引用、对比和深浅主题。
- 移除上一版官网主视觉、视频及相关资产，更新移动端和文档验收。

## 2026-11-23 · 第二版

- 将首页轴测图替换为用户 Previs2VideoBench 参考包内的真实生成视频，支持播放、暂停与四场景切换。
- 新增焊接白模与生成视频的 25 秒同步对照，保留来源、原速和处理记录。
- 采用炭灰、沙色及电光蓝按钮，全站切换为 CodeWorldModel 参考页面使用的 Figtree 字型。
- 收紧分区留白与标题尺寸，使用直接描述研究内容的正文。
- 增加视频解码、离屏暂停、失败状态、无脚本视频播放等验收。

## 2026-11-23 · 第一版

- 首页重构为项目官网：深色空间主视觉、研究方向、基准索引、近期论文、阅读路径与贡献入口。
- 原首页的完整检索迁至 `site/papers.html`，保留搜索、筛选、五种视图、引用、对比和深浅主题。
- 重做 README 封面、介绍与目录；简化装饰符号，按原分类保留全部论文条目与来源链接。
- 新增原创 SVG 图标、封面、空间图；使用本地 Manrope、Space Grotesk 字体，保留许可证。
- 首页与 README 统一从现有数据生成；兼容原有查询链接与基准入口。
- 新增设计规范与官网浏览器验收，更新部署和前端维护说明。

文献来源核验日期仍是数据中的 2026-10-23；这次改版不构成新一轮文献核验。
