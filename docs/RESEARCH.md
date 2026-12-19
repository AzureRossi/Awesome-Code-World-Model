# 核验记录与范围

## 2026-12-19 · 近期发现与资源复核

最近 14 天的七组 arXiv 和五组 GitHub 查询完整返回，去重后形成 58 条候选。基于原始摘要、选读的正文及官方项目／资源记录，收录其中 14 篇与可执行世界构建、代码代理渲染、真实到仿真、验证和仿真求解器直接相关的工作；一般控制策略、通用软件自动化与普通视频生成工作保留在范围之外。另整合 main 已新增的 13 条论文。当前 317 条、97 个具名评测协议。

更新前巡检 711 个唯一链接，发现 3 个 404。复核 PoE-World 的实际项目地址、保留 WorldRuler 官方页面并标记未确认访问的代码／数据、补入 CoCode World Data 的公开发布。更新 WorldRender 主数据、受访问门槛限制的 LoRA 和两个 Memory Benchmark 子套件，分开记录待发布的辅助数据；对 PrevisWorld 明确任务文本与源媒体的发布边界。更新后二次巡检覆盖 757 个唯一链接，732 个返回 200 或 206，25 个为重定向，未发现 404 或不可达链接。具体链接出处与核验日期见各论文 YAML。HTTP 状态与文件目录核对并不代表已下载完整数据或独立复现实验。


## 本轮更新：2026-11-24

在已认可版本的 **60** 条基础上新增 **110** 项（**109 篇论文＋1 个项目**），目录共 **170** 条，含 **55** 个具名基准／评测协议。保持现有研究分类、domain 和样式，恢复 README 原有图标。WorldStream 升级正式论文记录、3DCodeVerse 更新官方资源，二者不重复计数。

本轮实际执行 12 组 arXiv 检索，以 2026-10-12 至 2026-11-24 为主要窗口，并通过官方引用、其他清单和用户线索补漏；早期遗漏按真实首发日收录。累计发现 **285** 个 arXiv 候选，不宣称穷尽文献。Hugging Face 页面访问失败，因此没有声称完成 Daily Papers 检索；HF 下载链接仅根据官方 README 引用核对。

新增论文以一手元数据、摘要及官方资源为主；Code World Model 2.0、VOL-Agent、JevRSI 和 GTA 另查方法／评测片段。未逐篇阅读全文，也未独立复现实验。项目首发日期无法确认时保留 `Date TBC`。旧记录的核验日期单独保存，不因本轮维护全部改成今天。

## 本轮重点核对

- **Code World Model 2.0**：与初版分开收录。确认推理代码与官方权重入口；140 条正式评测序列长 6.58–20 秒，30 分钟赛车属于长程演示。GIF 播放帧率不作为推理吞吐。
- **MAVE**：已检查 `code/eval` 目录，评测脚本已公开，方法 pipeline 尚待发布；电影媒体需申请，未确认数据下载。
- **Coda-DaVinci**：共享仓库首页存在过期预告，实际方法子目录已包含源码、安装说明和测试。
- **WorldStream、WorldRuler、Spatial Harness、Fight World Model、PhysOPSD、BlenderFORGE**：项目页或预告不当作已发布完整代码；CoCode-World 仓库内容临时撤下。
- **3DCodeVerse**：纠正数据集到官方 `3dcodeverse/3dcodeverse-2m`，加入代码 showcase；程序数量与 code–condition pairs 分开记录。
- **GTAGym**：浏览器中重建 GTA V-derived 任务；103 个在线任务与 47 个图像任务分开。Native GTA V 迁移是另行人工视频核验的实验。
- **Spoken World**：作为官方开源项目纳入，不伪造论文身份；浏览器本地存储与十秒 clip 限制来自 README。

## 本轮新增与更新来源

每条归入原有主分类；domain 可多选。研究工作区的详细候选、检索状态及来源摘要快照保存在归档分支 archive/research-logs 的 research/2026-11-24/ 下。

| Work | Primary category | Domain | Source / review scope |
| --- | --- | --- | --- |
| Code World Model 2.0 / Invoker-Render | g_rendering | video, games | [selected method/evaluation sections](https://arxiv.org/abs/2611.22925) |
| Eidetic Code World Model / Paintress | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2611.28878) |
| Zing-1.0 | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2611.27336) |
| ContextRenderer | g_rendering | games, video | [abstract / linked official resources](https://arxiv.org/abs/2611.25838) |
| GameWM | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2611.19247) |
| MAVE | u_inverse | video, general | [abstract / linked official resources](https://arxiv.org/abs/2611.22464) |
| TelePhysica | u_inverse | physical, video | [abstract / linked official resources](https://arxiv.org/abs/2611.18078) |
| BWM-Forge | g_rendering | embodied, video | [abstract / linked official resources](https://arxiv.org/abs/2611.16221) |
| WorldDraft | g_rendering | video, physical | [abstract / linked official resources](https://arxiv.org/abs/2611.16217) |
| VibePrevisBench | g_scene | video, general | [abstract / linked official resources](https://arxiv.org/abs/2611.15789) |
| CoCode-World | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2611.15602) |
| Spatial Harness | u_reasoning | general, physical | [abstract / linked official resources](https://arxiv.org/abs/2611.11344) |
| Video-Coder | g_rendering | video, physical | [abstract / linked official resources](https://arxiv.org/abs/2611.09894) |
| PlayGen2 | a_representation | games | [abstract / linked official resources](https://arxiv.org/abs/2611.07867) |
| Gym-Anything for Robotics | g_learning | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2610.40565) |
| RFW-A | g_scene | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2610.40333) |
| CineU | g_scene | video, general | [abstract / linked official resources](https://arxiv.org/abs/2610.38468) |
| PhysEvolve | g_learning | physical | [abstract / linked official resources](https://arxiv.org/abs/2610.34921) |
| BoxWorld | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2610.36371) |
| Tempo-Zero | g_learning | video, games | [abstract / linked official resources](https://arxiv.org/abs/2610.32433) |
| WorldMirror | u_inverse | embodied | [abstract / linked official resources](https://arxiv.org/abs/2610.31834) |
| AnyGameRenderer | g_rendering | games, video | [abstract / linked official resources](https://arxiv.org/abs/2610.31466) |
| Spatial-Zero | g_learning | general | [abstract / linked official resources](https://arxiv.org/abs/2611.30424) |
| SceneAnything | u_inverse | general, video | [abstract / linked official resources](https://arxiv.org/abs/2611.25340) |
| GTA: Generative Tower of Agents | g_scene | general | [selected method/evaluation sections](https://arxiv.org/abs/2611.23727) |
| SceneAgent | g_scene | games, general | [abstract / linked official resources](https://arxiv.org/abs/2611.17821) |
| ASPIRE | u_inverse | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.13114) |
| HolidayFactory 1.0 | g_simulation | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2611.11789) |
| BlenderFORGE | g_scene | general | [abstract / linked official resources](https://arxiv.org/abs/2611.10768) |
| DyCraft | g_scene | video, physical | [abstract / linked official resources](https://arxiv.org/abs/2610.40754) |
| RuleForge | u_planning | general | [abstract / linked official resources](https://arxiv.org/abs/2610.38737) |
| 3DCodeEdit | g_scene | general | [abstract / linked official resources](https://arxiv.org/abs/2610.38231) |
| ScIntBench | g_scene | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2610.37326) |
| FilmFlow | g_scene | video | [abstract / linked official resources](https://arxiv.org/abs/2610.30753) |
| InfiniDream | g_scene | general | [abstract / linked official resources](https://arxiv.org/abs/2610.26853) |
| IndustrialCAD-1400 | g_scene | physical | [abstract / linked official resources](https://arxiv.org/abs/2610.24789) |
| SceneBloom | g_learning | embodied | [abstract / linked official resources](https://arxiv.org/abs/2610.32978) |
| WildAWM | a_software | software | [abstract / linked official resources](https://arxiv.org/abs/2610.26828) |
| WEDGE | g_learning | embodied | [abstract / linked official resources](https://arxiv.org/abs/2610.19420) |
| The Trinity | g_learning | general, embodied | [abstract / linked official resources](https://arxiv.org/abs/2610.36077) |
| FlipTest | a_representation | physical, video | [abstract / linked official resources](https://arxiv.org/abs/2611.19822) |
| Topology Relative to Reach in Certified CWMs | u_verification | physical, games | [abstract / linked official resources](https://arxiv.org/abs/2608.28541) |
| Omitted Modes in Continuous CWMs | u_verification | physical | [abstract / linked official resources](https://arxiv.org/abs/2608.17956) |
| Play-Adequacy vs Prediction-Accuracy | u_verification | games | [abstract / linked official resources](https://arxiv.org/abs/2607.14169) |
| World-Time Compute | g_learning | games, general | [abstract / linked official resources](https://arxiv.org/abs/2609.09163) |
| SceneEvolve | u_inverse | general | [abstract / linked official resources](https://arxiv.org/abs/2610.37046) |
| SceneRuler | u_reasoning | physical, video | [abstract / linked official resources](https://arxiv.org/abs/2611.26994) |
| WorldRuler | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2611.24869) |
| Gradient-Aware Turbulence Discovery | u_reasoning | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.16082) |
| SAGE | u_inverse | physical, general | [abstract / linked official resources](https://arxiv.org/abs/2611.02816) |
| Fight World Model | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2610.40607) |
| Wizard | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2610.40339) |
| State World Models / Stateful Harness | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2610.26811) |
| JevRSI | u_planning | games, general | [selected method/evaluation sections](https://arxiv.org/abs/2611.22432) |
| Algebraic World Model | u_planning | games | [abstract / linked official resources](https://arxiv.org/abs/2610.40503) |
| Reusable Visual Planning Systems | u_planning | games, general | [abstract / linked official resources](https://arxiv.org/abs/2610.19234) |
| LLM-IDEA | u_verification | physical | [abstract / linked official resources](https://arxiv.org/abs/2610.11253) |
| Memento 3 | u_planning | games | [abstract / linked official resources](https://arxiv.org/abs/2610.11794) |
| Kepler | u_planning | games | [abstract / linked official resources](https://arxiv.org/abs/2610.00834) |
| ChatAtom | g_simulation | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.26782) |
| PlayCraft | g_hybrid | games | [abstract / linked official resources](https://arxiv.org/abs/2611.26624) |
| OceanCoder | g_simulation | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.26333) |
| MorphTwin | u_inverse | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.25963) |
| PRIO | a_representation | physical, embodied | [abstract / linked official resources](https://arxiv.org/abs/2611.25500) |
| Coda-DaVinci | g_rendering | video, physical | [abstract / linked official resources](https://arxiv.org/abs/2611.26595) |
| VOL-Agent | g_rendering | video | [selected method/evaluation sections](https://arxiv.org/abs/2611.23950) |
| Validated Multi-Physics Workflows | g_simulation | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.23473) |
| RFW-S | g_scene | physical, embodied | [abstract / linked official resources](https://arxiv.org/abs/2611.23056) |
| EmbedGym | a_software | software, physical | [abstract / linked official resources](https://arxiv.org/abs/2611.21845) |
| GranularGPT | g_simulation | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.20551) |
| MechFoundry | g_simulation | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.14571) |
| PneuGen | g_simulation | physical, embodied | [abstract / linked official resources](https://arxiv.org/abs/2611.13344) |
| SoftPAT3D | g_scene | physical, embodied | [abstract / linked official resources](https://arxiv.org/abs/2611.11087) |
| SimuLean | g_simulation | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.10602) |
| CrossEnv | a_software | software | [abstract / linked official resources](https://arxiv.org/abs/2611.22777) |
| WebHarbor | a_software | software | [abstract / linked official resources](https://arxiv.org/abs/2611.03634) |
| WebAnything | a_software | software | [abstract / linked official resources](https://arxiv.org/abs/2610.37786) |
| SynthAPI | a_software | software | [abstract / linked official resources](https://arxiv.org/abs/2610.37648) |
| Trace2World | a_software | software | [abstract / linked official resources](https://arxiv.org/abs/2610.30792) |
| Davinci-Tool | a_software | software | [abstract / linked official resources](https://arxiv.org/abs/2610.16867) |
| Efficient 3D World Auditing | u_verification | games, general | [abstract / linked official resources](https://arxiv.org/abs/2611.25543) |
| Four-Level HVAC Validation | u_verification | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.25471) |
| Movie2Game-Bench | g_hybrid | games, video | [abstract / linked official resources](https://arxiv.org/abs/2611.24669) |
| 3D GameDev Arena | g_hybrid | games | [abstract / linked official resources](https://arxiv.org/abs/2611.24073) |
| Solver2System | u_verification | physical | [abstract / linked official resources](https://arxiv.org/abs/2611.21964) |
| Evaluating LLM-Generated World Models | u_planning | games, general | [abstract / linked official resources](https://arxiv.org/abs/2611.14419) |
| Frontier3DBench | g_scene | general, games | [abstract / linked official resources](https://arxiv.org/abs/2611.09017) |
| OCTAVE | g_hybrid | games | [abstract / linked official resources](https://arxiv.org/abs/2611.17681) |
| SceneAgent: Captures to Simulation | u_inverse | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2610.34745) |
| Game-Creation-Agents | g_hybrid | games | [abstract / linked official resources](https://arxiv.org/abs/2610.16776) |
| VETR | u_verification | general | [abstract / linked official resources](https://arxiv.org/abs/2610.13098) |
| USDCraft | u_inverse | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2610.11322) |
| Code2Games | g_hybrid | games | [abstract / linked official resources](https://arxiv.org/abs/2610.05033) |
| EnvDreamer | g_learning | embodied | [abstract / linked official resources](https://arxiv.org/abs/2610.04301) |
| RoboChemGym | g_learning | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2610.02708) |
| WorldSketch | u_planning | embodied | [abstract / linked official resources](https://arxiv.org/abs/2611.00513) |
| DR-WM | a_representation | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2610.17630) |
| D-World | u_planning | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2610.17114) |
| RoleWorld | u_planning | games | [abstract / linked official resources](https://arxiv.org/abs/2610.13172) |
| PhysOPSD | g_rendering | video, physical | [abstract / linked official resources](https://arxiv.org/abs/2611.12411) |
| Script2Play | g_learning | games | [abstract / linked official resources](https://arxiv.org/abs/2611.11136) |
| Game2Player | g_learning | games | [abstract / linked official resources](https://arxiv.org/abs/2611.24154) |
| SimAudit | u_verification | embodied | [abstract / linked official resources](https://arxiv.org/abs/2611.25179) |
| Ego2World | u_planning | embodied | [abstract / linked official resources](https://arxiv.org/abs/2610.02715) |
| PROWBench | g_rendering | games, video | [abstract / linked official resources](https://arxiv.org/abs/2610.02205) |
| RoboBuilder | g_simulation | embodied, physical | [abstract / linked official resources](https://arxiv.org/abs/2611.23855) |
| CodeCap-Bench | u_inverse | video, general | [abstract / linked official resources](https://arxiv.org/abs/2610.37341) |
| CodeReel | g_rendering | video | [abstract / linked official resources](https://arxiv.org/abs/2611.22967) |
| GTAGym / GTAVBench | g_learning | games | [abstract / linked official resources](https://arxiv.org/abs/2611.13028) |
| Spoken World | g_hybrid | general, games, video | [official project / abstract](https://github.com/ryannli/spoken-world) |
| 3DCodeVerse | g_scene | general | [official project / abstract](https://github.com/gaoypeng/3dcodeverse) |
| WorldStream | g_hybrid | games | [official project / abstract](https://arxiv.org/abs/2610.28827) |

## 历史核验记录：2026-10-21 至 2026-10-23

以下为旧版本记录，数量与发布状态属于当时快照；当前统计和本轮修正以上文为准。

来源核验日期：**2026-10-21**。本轮精修后目录共 **58** 条，包括 **53** 篇 arXiv 工作与 **5** 项官方报告／项目，保留首版全部 44 条。主要阅读粒度是 arXiv 元数据、摘要和官方项目说明；对部分基准阅读了全文中的任务与评测章节，未声称完成全部论文全文审核或独立实验复现。

## Benchmark 与基础组件补充

新增 14 项，建立 21 个具名 Benchmark 协议的横向索引。Video2World 和 3DCodeVerse 原已收录，本轮补充其代码／数据集链接、评测入口和数据规模说明，不重复添加。

| 新条目 | 已读取的一手来源 | 分类与核验重点 |
| --- | --- | --- |
| 4DCodeBench | [arXiv](https://arxiv.org/abs/2610.03715)、[README](https://github.com/4DCodeBench/4DCodeBench) | 100 真实＋100 合成视频；外观、几何、2D／3D 动态分开评分 |
| BVB / Blender-VideoBench | [arXiv](https://arxiv.org/abs/2609.15478)、[项目与协议](https://yoloytang.me/BVB/) | 288 室内视频；Dual VQA 测时空事实，Latent Similarity 测布局／运动；不是接触物理认证 |
| BlenderWorld | [arXiv](https://arxiv.org/abs/2610.23986)、[QwenLM README](https://github.com/QwenLM/BlenderWorld) | 223 任务、2,651 二元标准；可编辑 Blender 产物与真实参考 |
| PhysCodeGym | [arXiv](https://arxiv.org/abs/2610.17288)、[README](https://github.com/ShaoShuai0605/PhysCodeGym) | 156 任务，43 项带反事实检查；原生场景物理测量可发现视频外观掩盖的问题 |
| PhySimCode | [arXiv](https://arxiv.org/abs/2610.15722)、[README](https://github.com/SourajaKundu/PhySimCode) | 视频＋引擎名输入，规律、参数、代码输出；160,614 语料与 2,430 公开评测视频分开记录 |
| ExeWorldBench | [摘要](https://arxiv.org/abs/2610.15166)、[项目仓库](https://github.com/Helen1p/ExeWorldBench) | 单机制、机制组合、意图驱动世界合成；仓库主要是项目／数据入口，未把它认定为已发布完整评测代码 |
| Code4Scene | [全文任务／评测章节](https://arxiv.org/html/2609.36777v1)、[README](https://github.com/SimWorld-AI/Code4Scene) | 原生 Unreal 场景检查；论文 190 案例／95 公开，README 160 构建任务／20 Research Track，保留版本差异 |
| GPUPhysBench | [全文方法／评测章节](https://arxiv.org/html/2609.35639v1) | 50 GPU 物理实现任务；正确性与速度分开，未找到可靠官方代码链接 |
| 3DCodeBench | [arXiv](https://arxiv.org/abs/2606.01057)、[项目](https://www.3dcodebench.com/) | 程序化建模与 3DCodeArena 人类偏好；首次提交 2026-05-31，不用编号月份替代日期 |
| BlenderGym | [全文任务／评测章节](https://arxiv.org/html/2504.01786v1)、[README](https://github.com/richard-guyunqi/BlenderGym-Open) | 起始脚本和目标图像驱动的五类编辑，研究 generator／verifier 的推理扩展 |
| SceneCraft | [Blender code 版本摘要](https://arxiv.org/abs/2403.01248) | 2024 年前序工作；代码场景图、视觉修正、脚本库与视频生成控制 |
| WorldStream | [README](https://github.com/krennic999/WorldStream)、[系统设计博客](https://krennic999.github.io/WorldStream/blog/) | 分层语义计划＋本地程序化生成＋持久状态；当前 Code coming soon，博客更新日不当作首发日 |
| H3 Streaming VAE Decoder | [SolarX-Team README](https://github.com/SolarX-Team/H3-Streaming-VAE-Decoder)、[方法博客](https://solarx-team.github.io/H3-Streaming-VAE-Decoder/) | 无未来 latent 的解码与亮度修正；另外兼容 NVIDIA 蒸馏 decoder，自身不维护世界状态 |

3DCodeVerse 官方页将约 2.03M **code–condition pairs** 与 269,597 **executable programs** 区分，并说明 3DCodeBench 评测拆分保留。本目录采用这个口径，避免把 pair 数误写成独立程序数。

WorldStream 博客明确：模型输出结构化语义计划，行为执行由本地能力模块负责；并未声称实时合成任意物理或动画代码。预取和缓存支持持续探索，所报约 2.3 秒是 warm-cache 的 plan-to-scene 估计。与它同名的信号数据集、普通游戏地图插件及 LeRobot loader 不收入本条目。

H3 解码博客只明确到 2026 年 10 月，保留日级日期未知。其解码耗时从 latent 到达后计算，不能与 StreamRender-H3 的 diffusion step 或整条按键到显示链路混用。支持 NVIDIA 学生权重也不等于该仓库训练了同一个模型。

本轮检索使用 arXiv 的标题检索、两组扩展检索（分别最多 80、150 条）、前序工作的具名检索，以及 GitHub 官方仓库和项目页交叉核对。扩展检索不是穷尽目录：排除仅输出问答、纯视频扩散、一般软件编程和其他领域同名项。重要的未采纳例子包括 SceneBench 的空间问答、同名 SceneCraft 的 NeRF 路线，以及与代码世界表示无关的 WorldStream 信号编码论文。

## 用户提供的条目

| 输入简称 | 规范条目 / 核验来源 | 处理 |
| --- | --- | --- |
| Code World Model | [Coding Agent as World Brain](https://arxiv.org/abs/2608.25927) | 持续可交互世界 |
| SolarRenderer | [SolarRenderer](https://arxiv.org/abs/2610.28630) | 结构条件神经渲染 |
| streaming code world model | [Streaming Code World Model](https://github.com/TingtingLiao/streaming-code-world-model) | 社区流式扩展；项目型条目；非实时 |
| code video model | [Code Video Model](https://code-video-model.github.io/) | 官方技术报告；未找到对应 arXiv 时不编造编号 |
| Matrix-Game-4 | [Matrix-Game 4.0](https://arxiv.org/abs/2610.27999) | 核心：游戏引擎负责状态与规则 |
| streamrenderh3 | [StreamRender-H3 官方研究博客](https://nvlabs.github.io/Sana/Sol-Engine/StreamRender-H3/) | 用户补充官方链接后核验；不冒充独立 arXiv 论文 |
| Programmable World Model | [Programmable World Model](https://arxiv.org/abs/2609.10540) | 持续状态、可编程规则 |
| agentGarten | [AgentGarten](https://arxiv.org/abs/2610.12374) | 世界用于智能体学习 |
| WorldSolver | [WorldSolver](https://arxiv.org/abs/2610.08720) | 求解器生成；交叉关联评测 |
| Video2World | [Video2World](https://arxiv.org/abs/2610.04432) | 逆向理解与功能评测 |
| Text2Sim | [Text2Sim](https://arxiv.org/abs/2609.36593) | 可执行物理模拟生成 |
| Physis-Lang | [Physis-Lang](https://arxiv.org/abs/2609.40358) | 相邻物理语言路线 |
| worldagent | [WorldAgent](https://arxiv.org/abs/2609.33208) | 验证引导物理构建 |
| code plans, diffusion renders | [CoDeR](https://arxiv.org/abs/2609.26458) | 使用正式标题，保留 CoDeR 简称 |
| veriphy | [VeriPhy](https://arxiv.org/abs/2609.03153) | 物理证据与验证；排除同名通信／验证论文 |
| code2worlds-2 | [Code2Worlds-2](https://arxiv.org/abs/2610.17651) | 与第一版分别收录 |
| code as worlds | [Code as Worlds](https://arxiv.org/abs/2608.27549) | 可执行物理推理 |
| CWM | [CWM (Meta)](https://arxiv.org/abs/2510.02387) | 软件执行世界，正式标题保留 Open-Weights |
| swe-world | [SWE-World](https://arxiv.org/abs/2602.03419) | 软件执行环境的学习代理 |
| mpmworlds | [MPMWorlds](https://arxiv.org/abs/2606.01538) | 视频逆向物理与外推 |
| VideoCoCo | [VideoCoCo](https://arxiv.org/abs/2607.27380) | 前序代码预演与视频生成 |

## 额外补充

近期新增包括 [NeoWorld-3](https://arxiv.org/abs/2610.27690)、[CEGame-Bench](https://arxiv.org/abs/2610.26098)、[Modelica 系统辨识](https://arxiv.org/abs/2610.25019)、[3DCodeVerse](https://arxiv.org/abs/2610.22341)、[Mallea](https://arxiv.org/abs/2610.21283)、[RoboSimStudio](https://arxiv.org/abs/2610.18835) 和软件世界方向的 [ANTE](https://arxiv.org/abs/2610.15368)。

研究脉络还补充 Recursive Code World Models、GameDirector、VisualPatchWorld、SimWorlds、SceneCode、SimWorld Studio、GS-Agent、Code2Worlds、General Game Playing、Debugging Code World Models、World Programs、RoboGen、Holodeck、GIF-MCTS、PhysDreamer 和 FactorSim。所有条目的原始标题、首次提交日期和作者来自其 arXiv 记录。

没有把 EmbodiedEvo 仅凭 coding agent 关键词收入核心目录：其主要代码职责是控制策略与技能积累，而非构建世界或推断世界机制。没有将所有普通 3D／视频生成、机器人 code policy 和 Matrix-Game 早期版本自动纳入核心。

## 检索来源和边界

1. 阅读参考仓库及网页，关注问题驱动分类、月份导航与检索方式。
2. 通过 arXiv API 检索 Code World Model 及用户指定标题；扩大至 executable worlds、simulation、world programs、rendering 等邻近词。
3. 对近两周的 coding-agent / executable-world 结果进行人工筛查，并结合官方 GitHub 和项目页补核不在 arXiv 的作品。
4. 对没有可靠首发日期的官方项目保留 `published: null`。GitHub 仓库创建时间可能早于公开发布，不替代论文日期。已核验不代表已核验每一个字段。
5. 将每条记录的 `verification.source`、`basis`、`checked` 与每个资源链接的 `provenance` 写入数据；摘要可在网页详情中展开。

首轮近期广义查询按提交时间返回最新 80 条，命中范围停留在 10 月 13 日左右；其更早部分由命名检索和 Code World Model 检索补充。这不是全库穷尽搜索。后续每日爬虫会报告查询结果截断，并交给维护者复核覆盖率。

网页上的最近列表使用首次提交日期，避免把 arXiv ID 月份直接当成日期。尤其 CWM 的编号为 2510.02387，而元数据首次提交是 **2025-09-30**。

## 资源和声明的证据级别

- `primary_abstract`：身份、日期、作者及摘要已检查；机制标签是摘要层面的编辑判断。
- `official_project`：核对官方项目页／README 的内容与资源指向。
- `full_text`：阅读了全文中与分类有关的具体章节；本轮用于 BlenderGym、Code4Scene、GPUPhysBench 的任务与评价分析，不表示全文逐字审核或实验复现。

参考排版修订版采用原参考目录的徽标约定：`🌟 Classic` 表示编辑选取的类别代表作；`✅ Open Source` 表示已找到代码、权重、数据或官方项目页；`❌️ Not Open Source` 表示已检查来源中暂未找到这类公开资源。它们是资源发现标签，不是许可证或复现完整性认证。“Paper / Code / Project / Data / Weights”链接仍分别显示实际资源类型；仅有论文链接不会得到 ✅。

上一轮从 arXiv 元数据的 comment 字段及已核验官方仓库补充 23 个资源链接，覆盖 SolarRenderer、Matrix-Game 4.0、AgentGarten、Video2World、Code as Worlds、VideoCoCo 等。当时 31 条记录有公开资源，13 条暂未找到。本轮继续补充新基准和数据链接；最新状态以每条记录的 `resource_status` 为准。

八篇 🌟 代表作是 Code World Model、VideoCoCo、Code2Worlds、RoboGen、Code as Worlds、MPMWorlds、GIF-MCTS 和 World Programs。它们分别代表持续代码世界、代码预演、动态模拟生成、生成式环境学习、可执行物理假设、逆物理外推、转移程序搜索和早期世界程序。此选择不表示引用量排名，也不把近期工作宣称为历史经典。

## 参考

- [Awesome Interactive World Model](https://github.com/EasonTuT/Awesome-Interactive-World-Model)
- [arXiv API 用户手册](https://info.arxiv.org/help/api/user-manual.html)
- [StreamRender-H3 官方博客](https://nvlabs.github.io/Sana/Sol-Engine/StreamRender-H3/)
- [Code Video Model 官方报告](https://code-video-model.github.io/tech_report.pdf)
