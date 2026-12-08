# 2026-12-08 文献补充与分类细化审计

- 基线：170 条。新增 91 篇论文，共 261 条；基准协议 55 → 81 个。旧记录除主分类、交叉类别和代表作标记外，其余字段不变。
- 检索：沿用 2026-11-24 的 12 组 arXiv 查询，并增加 code-to-video／previs、代码监督、视觉到代码、游戏生成 4 组，时间窗 2026-11-20 至 2026-12-08。另以标题检索补齐用户点名论文。共汇集 313 个 arXiv 候选，排除已收录及上轮已决定的条目后，按标题筛出 116 篇阅读摘要。
- 决定：检索候选中收录 90 篇，排除 26 篇；另按用户补充收录 WorldRender（2612.11702，2026-12-07 首次提交），理由见 `candidate-decisions.json`。其中 Asset4D-Bench 的最新 arXiv 版本已被作者撤回；WorldEdge 的摘要无法确认代码是世界表示；CineAct 以 LLM 维护场景图而非可执行代码，作为 Alternative representations 对照收录。
- 审读范围：新增条目阅读 arXiv 摘要。资源链接来自摘要、arXiv 页面和 HTML 正文中的官方链接，逐一请求确认可访问。未逐篇通读全文，未复现实验。
- 访问限制：本轮 huggingface.co 无法访问，HF 数据集与权重均未收录，已在各条 `resource_status.basis` 中注明。raw.githubusercontent.com 无法访问；GitHub 搜索 API 受未认证限额约束，只对部分无资源条目做了补查。标为 ❌ 的条目只表示本轮未找到资源，不能证明资源不存在。
- 分类调整的理由见 `docs/TAXONOMY.md` 的“本轮判断与调整（2026-12-08）”。`selection.json` 记录新增、迁移与代表作标记。

## 用户点名清单

CodingDINO、PrevisWorld 🌟、ProxyGenBench、FrontierVideo、CineCoder、CodeArtist（论文题为 *Can Code Carry Artistic Style? Executable Programs as Transferable Art*）、Code2RSI、WorldRender 🌟 已收录。WorldDraft、CodeReel、Spoken World、PhysOPSD 🌟、MAVE 🌟 为已有条目，本轮复核了分类：PhysOPSD 归入新类 Code as supervision，CodeReel 归入 Code-directed video & previs，Spoken World 归入 Game & interactive world authoring，WorldDraft 保留在 Generative rendering of code proxies，MAVE 保留在 Visual inverse graphics 并交叉关联 previs。

## 分类复核（同日第二轮）

逐条复核了 261 条记录的主分类与交叉类别，规则写在 `docs/TAXONOMY.md`：每篇只放在最适合的位置，真正两属时才双列。新增 `benchmark_paper` 字段，标记 49 篇以评测协议为主要贡献的论文，它们在 README 的 Benchmarks & Evaluation 区按任务组完整列出。

## 数据集分区（同日第三轮）

新增 `dataset_paper` 字段和 📦 Datasets & Corpora 分区。7 篇以可复用数据为主要贡献的论文在该区完整列出，判定规则见 `docs/TAXONOMY.md`。
