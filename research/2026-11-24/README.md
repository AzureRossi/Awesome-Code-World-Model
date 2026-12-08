# 2026-11-24 文献补充审计

- 基线：60 条。新增 109 篇论文和 Spoken World 项目，共 170 条；WorldStream 和 3DCodeVerse 原记录更新，不重复计数。
- 覆盖截至 2026-11-24 的公开来源。12 组 arXiv 查询覆盖 2026-10-12 至 2026-11-24（具名 CWM 查询不限日期），再以其他 awesome 清单、官方项目引用和用户点名查漏。共汇集 285 个 arXiv 候选，候选数不等于逐篇全文审读数。
- 新增论文读取摘要；CWM 2.0、VOL-Agent、JevRSI、GTA 额外查阅方法/评测片段。其余候选按搜索元数据/标题或摘要筛查，未逐篇全文审核；未复现实验。
- 现有 taxonomy、domain 枚举和已认可配色保持不变。旧记录核验日除明确重查项外保留原值，Collection updated 是目录维护日期。
- Hugging Face 页面本轮连接失败，不能宣称覆盖其 Daily Papers。HF 资源只在官方 README 明确提供时保留引用，未确认下载或实际运行。
- `selection.json` 记录本轮全部新增/更新、来源、类别和资源状态；`candidate-decisions.json` 记录候选与纳入决定；`primary-metadata.json` 保存实际获取的摘要和元数据。
- `*-log.json` 保存检索 URL、状态、SHA-256 和原始缓存文件名。原网页缓存未随包分发；file 字段相对研究工作区，不是本 ZIP 内链接。
- `enrich-records.reference.py` 是本轮整理脚本的参考快照，依赖本地缓存。正式维护与复建使用工程根目录的 `data/papers.json` 和 `scripts/build.py`。

## 范围和边界

普通神经视频/几何生成、泛机器人测评和仅动作策略不自动加入核心列表。PlayGen2、PRIO、DR-WM、FlipTest 作为原有 Alternative representations 对照项。CodeReel 是制作执行效率组件；GTAGym 是已有游戏任务重建与参数化环境生成；Spoken World 是项目，不伪造论文或首发日期。

## 用户点名清单

Game2Player、CodeReel、Spoken World、PhysOPSD、GTAGym、WorldDraft、Wizard 均已纳入；3DCodeVerse 更新原条目及官方数据入口。
