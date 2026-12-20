# Research scope and verification history

## 2026-12-19 · Recent discovery and resource review

Seven arXiv and five GitHub queries covering the preceding 14 days returned complete result sets, yielding 58 unique candidates after deduplication. Review of primary abstracts, selected full-text sections and official project and resource records led to the inclusion of 14 papers directly related to executable world construction, code-proxy rendering, real-to-sim, verification and simulation solver generation. General control policies, general software automation and ordinary video generation remained outside the scope. The update also incorporated 13 papers already added on main. This snapshot contains 317 records and 97 named evaluation protocols.

The pre-update audit covered 711 unique links and found three HTTP 404 responses. The review confirmed PoE-World's actual project URL, retained the official WorldRuler page while marking access to its code and data unconfirmed, and added the released CoCode World Data resource. WorldRender's main dataset, access-gated LoRA and two Memory Benchmark suites were updated, with the pending auxiliary dataset recorded separately. The PrevisWorld record clarifies the release boundary between task text and source media. The second audit covered 757 unique links, of which 732 returned 200 or 206 and 25 were redirects. No 404 or unreachable links were found. Each paper's YAML preserves the specific link provenance and verification date. The audit checked HTTP responses and file listings. Full dataset downloads and independent replication were outside its scope.

## 2026-11-24 update

The previously accepted collection of **60** records was expanded by **110** items (**109 papers and one project**), for **170** records and **55** named benchmark and evaluation protocols. Research categories, domain fields and styling were preserved, and the original README icons were restored. WorldStream was upgraded to a formal paper record and 3DCodeVerse's official resources were updated, without duplicate entries.

This review ran 12 arXiv queries with a primary search window of 2026-10-12 to 2026-11-24. Official citations, other collections and user suggestions uncovered additional works. Earlier omissions were indexed using their actual first-publication dates. A total of **285** arXiv candidates were discovered in this limited search. Hugging Face pages were inaccessible, so Daily Papers discovery remained incomplete. Hugging Face download links were checked against official README references.

The primary evidence for new papers comprised original metadata, abstracts and official resources. Selected method and evaluation sections of Code World Model 2.0, VOL-Agent, JevRSI and GTA were also checked. The review did not cover the entire text of every paper or independently reproduce experiments. Official projects with unconfirmed first-release dates retained `Date TBC`. Earlier verification dates were retained individually.

## Key review findings

- **Code World Model 2.0** is indexed separately from the first version. Inference code and official weights were confirmed. The 140 formal evaluation sequences last 6.58–20 seconds, and the 30-minute racing sequence is a long-horizon demonstration. The GIF playback frame rate and model inference throughput are distinct measures.
- **MAVE** has released evaluation scripts in `code/eval`. The method pipeline remains pending, movie media require an application, and data downloading was unconfirmed.
- **Coda-DaVinci** has an outdated announcement on the shared repository's front page. Its method subdirectory contains implementation, installation instructions and tests.
- **WorldStream, WorldRuler, Spatial Harness, Fight World Model, PhysOPSD and BlenderFORGE** had project pages or release announcements. A complete code release remained unconfirmed. CoCode-World's repository contents were temporarily withdrawn.
- **3DCodeVerse** was corrected to the official `3dcodeverse/3dcodeverse-2m` dataset and its code showcase was added. Program counts and code–condition pair counts are separate.
- **GTAGym** reconstructs GTA V-derived tasks in a browser. The 103 online tasks and 47 image tasks are separate. Native GTA V transfer is an additional experiment evaluated manually on video.
- **Spoken World** is an official open-source project. Its paper identity remained unconfirmed. The README documents browser-local storage and the ten-second clip limit.

## Newly added and updated sources

Each record uses an existing primary category; `domain` may include multiple values. Detailed candidates, search status and source-abstract snapshots from the research workspace are archived under `research/2026-11-24/` on the `archive/research-logs` branch.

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

## Historical verification record · 2026-10-21 to 2026-10-23

The counts and release states below describe earlier snapshots. The preceding sections provide more recent collection statistics and corrections.

Source verification date was **2026-10-21**. Following refinement, the collection held **58** records, comprising **53** arXiv works and **5** official reports or projects, including all 44 entries from the first version. Evidence primarily comprised arXiv metadata, abstracts and official projects. For selected benchmarks, the task and evaluation sections of the full paper were reviewed. Full-paper review of the entire collection and independent reproduction were outside this review scope.

## Benchmark and component additions

Fourteen items were added, establishing a cross-reference index of 21 named benchmark protocols. Video2World and 3DCodeVerse were already included. Their code, dataset and evaluation links and dataset scale notes were expanded in their existing records.

| New entry | Primary sources read | Classification and review focus |
| --- | --- | --- |
| 4DCodeBench | [arXiv](https://arxiv.org/abs/2610.03715), [README](https://github.com/4DCodeBench/4DCodeBench) | 100 real and 100 synthetic videos. Appearance, geometry, 2D and 3D dynamics score separately. |
| BVB / Blender-VideoBench | [arXiv](https://arxiv.org/abs/2609.15478), [project and protocol](https://yoloytang.me/BVB/) | 288 indoor videos. Dual VQA measures spatiotemporal facts, while Latent Similarity measures layout and motion. Contact-physics validation is outside this protocol. |
| BlenderWorld | [arXiv](https://arxiv.org/abs/2610.23986), [QwenLM README](https://github.com/QwenLM/BlenderWorld) | 223 tasks, 2,651 binary criteria, editable Blender artifacts and real references. |
| PhysCodeGym | [arXiv](https://arxiv.org/abs/2610.17288), [README](https://github.com/ShaoShuai0605/PhysCodeGym) | 156 tasks, of which 43 include counterfactual checks. Native scene physics measurements can reveal errors hidden by visual appearance. |
| PhySimCode | [arXiv](https://arxiv.org/abs/2610.15722), [README](https://github.com/SourajaKundu/PhySimCode) | Video and engine name as inputs, laws, parameters and code as outputs. The 160,614-item corpus and the 2,430 public evaluation videos are recorded separately. |
| ExeWorldBench | [abstract](https://arxiv.org/abs/2610.15166), [project repository](https://github.com/Helen1p/ExeWorldBench) | Individual mechanisms, mechanism composition and intent-driven world synthesis. The repository primarily serves as a project and dataset entry point. Full evaluation code release was unconfirmed. |
| Code4Scene | [full-text task and evaluation sections](https://arxiv.org/html/2609.36777v1), [README](https://github.com/SimWorld-AI/Code4Scene) | Native Unreal scene checks. The paper reports 190 cases with 95 public, while the README lists 160 construction tasks and 20 Research Track tasks. Both version-specific counts are preserved. |
| GPUPhysBench | [full-text method and evaluation sections](https://arxiv.org/html/2609.35639v1) | 50 GPU physics implementation tasks. Correctness and speed are separate, and a reliable official code link was unavailable. |
| 3DCodeBench | [arXiv](https://arxiv.org/abs/2606.01057), [project](https://www.3dcodebench.com/) | Procedural modeling and 3DCodeArena human preference. First submission was 2026-05-31, which differs from the month in the arXiv identifier. |
| BlenderGym | [full-text task and evaluation sections](https://arxiv.org/html/2504.01786v1), [README](https://github.com/richard-guyunqi/BlenderGym-Open) | Five types of edits driven by an initial script and target image. Studies inference scaling of generator and verifier. |
| SceneCraft | [Blender-code version abstract](https://arxiv.org/abs/2403.01248) | Precursor from 2024, with code scene graphs, visual correction, script libraries and video generation control. |
| WorldStream | [README](https://github.com/krennic999/WorldStream), [system design blog](https://krennic999.github.io/WorldStream/blog/) | Hierarchical semantic planning, local procedural generation and persistent state. Code was announced as forthcoming. The blog update date is distinct from first release. |
| H3 Streaming VAE Decoder | [SolarX-Team README](https://github.com/SolarX-Team/H3-Streaming-VAE-Decoder), [method blog](https://solarx-team.github.io/H3-Streaming-VAE-Decoder/) | Decoding without future latents and brightness correction, with support for NVIDIA's distilled decoder. World state lives outside the decoder. |

The official 3DCodeVerse page distinguishes approximately 2.03M **code–condition pairs** from 269,597 **executable programs** and reserves the 3DCodeBench evaluation splits. The collection uses these separate counting units.

The WorldStream blog specifies a structured semantic-plan output, with behavior executed by local capability modules. Real-time synthesis of arbitrary physics or animation code was unconfirmed. Prefetching and caching support continued exploration. The reported approximately 2.3 s is a warm-cache plan-to-scene estimate. The similarly named signal dataset, ordinary game-map plugin and LeRobot loader are separate works outside this record.

The H3 decoding blog specifies only October 2026, so the day remains unconfirmed. Its decoding time is measured starting when a latent arrives. StreamRender-H3 diffusion steps and the full key-to-display pipeline have different timing scopes. NVIDIA's student weights were trained externally and are supported by this repository.

Searches included arXiv title searches, two expanded queries capped at 80 and 150 results respectively, named searches for precursor works, and cross-checks against official GitHub repositories and project pages. The searches had limited coverage. Exclusion criteria included question-answer-only output, pure video diffusion, general software programming and unrelated works with the same name. Examples were SceneBench's spatial question answering, the unrelated SceneCraft NeRF approach and a WorldStream signal-coding paper unrelated to code world representations.

## User-supplied entries

| Submitted shorthand | Canonical record / verification source | Treatment |
| --- | --- | --- |
| Code World Model | [Coding Agent as World Brain](https://arxiv.org/abs/2608.25927) | Persistent interactive worlds |
| SolarRenderer | [SolarRenderer](https://arxiv.org/abs/2610.28630) | Structure-conditioned neural rendering |
| streaming code world model | [Streaming Code World Model](https://github.com/TingtingLiao/streaming-code-world-model) | Community streaming extension, project record, offline speed |
| code video model | [Code Video Model](https://code-video-model.github.io/) | Official technical report, arXiv identifier unconfirmed |
| Matrix-Game-4 | [Matrix-Game 4.0](https://arxiv.org/abs/2610.27999) | Core work, with a game engine responsible for state and rules |
| streamrenderh3 | [StreamRender-H3 official research blog](https://nvlabs.github.io/Sana/Sol-Engine/StreamRender-H3/) | Verified using the additional official link supplied by the user. Official project record. |
| Programmable World Model | [Programmable World Model](https://arxiv.org/abs/2609.10540) | Persistent state and programmable rules |
| agentGarten | [AgentGarten](https://arxiv.org/abs/2610.12374) | Worlds for agent learning |
| WorldSolver | [WorldSolver](https://arxiv.org/abs/2610.08720) | Solver generation, cross-category evaluation |
| Video2World | [Video2World](https://arxiv.org/abs/2610.04432) | Inverse understanding and functional evaluation |
| Text2Sim | [Text2Sim](https://arxiv.org/abs/2609.36593) | Executable physical simulation generation |
| Physis-Lang | [Physis-Lang](https://arxiv.org/abs/2609.40358) | Adjacent physical-language approach |
| worldagent | [WorldAgent](https://arxiv.org/abs/2609.33208) | Verification-guided physical construction |
| code plans, diffusion renders | [CoDeR](https://arxiv.org/abs/2609.26458) | Uses the official title and preserves CoDeR shorthand |
| veriphy | [VeriPhy](https://arxiv.org/abs/2609.03153) | Physical evidence and verification. Same-name communication and verification papers excluded. |
| code2worlds-2 | [Code2Worlds-2](https://arxiv.org/abs/2610.17651) | Separate record from the first version |
| code as worlds | [Code as Worlds](https://arxiv.org/abs/2608.27549) | Executable physical reasoning |
| CWM | [CWM (Meta)](https://arxiv.org/abs/2510.02387) | Software execution worlds. The official title preserves Open-Weights. |
| swe-world | [SWE-World](https://arxiv.org/abs/2602.03419) | Learned agents for software execution environments |
| mpmworlds | [MPMWorlds](https://arxiv.org/abs/2606.01538) | Inverse physics and extrapolation from video |
| VideoCoCo | [VideoCoCo](https://arxiv.org/abs/2607.27380) | Precursor for code previs and video generation |

## Additional coverage

Recent additions include [NeoWorld-3](https://arxiv.org/abs/2610.27690), [CEGame-Bench](https://arxiv.org/abs/2610.26098), [Modelica system identification](https://arxiv.org/abs/2610.25019), [3DCodeVerse](https://arxiv.org/abs/2610.22341), [Mallea](https://arxiv.org/abs/2610.21283), [RoboSimStudio](https://arxiv.org/abs/2610.18835), and [ANTE](https://arxiv.org/abs/2610.15368) in the software world direction.

Precursor and contextual works were expanded with Recursive Code World Models, GameDirector, VisualPatchWorld, SimWorlds, SceneCode, SimWorld Studio, GS-Agent, Code2Worlds, General Game Playing, Debugging Code World Models, World Programs, RoboGen, Holodeck, GIF-MCTS, PhysDreamer and FactorSim. Their original titles, first submission dates and authors come from the arXiv records.

EmbodiedEvo's main use of code concerns control policies and skill accumulation, outside the core focus on world construction and inference of world mechanisms. General 3D and video generation, robot code policies and earlier Matrix-Game versions require substantive scope evidence for inclusion.

## Search sources and boundaries

1. Review the reference repository and website, focusing on research question-based categorization, monthly navigation and search interactions.
2. Search the arXiv API for Code World Model and user-specified titles. Expand to related terms including executable worlds, simulation, world programs and rendering.
3. Manually screen the preceding two weeks of coding-agent and executable-world results, and supplement non-arXiv works using official GitHub repositories and project pages.
4. Use `published: null` for official projects with unconfirmed first-release dates. GitHub repository creation can precede public release and is distinct from paper publication. Verification scope varies across fields.
5. Record each paper's `verification.source`, `basis` and `checked` and each resource link's `provenance` in the data. Source abstracts can be expanded in the website detail view.

The initial broad recent-work query returned the latest 80 submissions, reaching approximately October 13. Earlier coverage was supplemented by named searches and Code World Model queries. Overall coverage was limited to the searched results. Subsequent daily discovery reports will flag truncated searches for maintainer coverage review.

The website's recent list uses the first-submission date recorded in metadata. CWM has identifier 2510.02387 and a first-submission date of **2025-09-30**.

## Evidence levels for resources and claims

- `primary_abstract` covers checked research identity, date, authors and abstract. Mechanism labels reflect editorial reading of the abstract.
- `official_project` covers official project pages or README content and resource destinations.
- `full_text` covers specific full-text sections relevant to categorization. This review used it for the task and evaluation analysis of BlenderGym, Code4Scene and GPUPhysBench. Full close reading and replication remain separate activities.

The historical layout adopted the reference catalog's badge convention. `🌟 Classic` identified an editorial representative work. `✅ Open Source` indicated a discovered code, weights, data or official project resource. `❌️ Not Open Source` indicated that no such public resources had been found in reviewed sources. These were resource-discovery labels with limited scope. Actual resource types continued to use Paper, Code, Project, Data and Weights links. The resource badge required a non-paper link, and license or reproducibility verification was outside its meaning.

The preceding review added 23 resource URLs from arXiv metadata comments and checked official repositories, including SolarRenderer, Matrix-Game 4.0, AgentGarten, Video2World, Code as Worlds and VideoCoCo. At that time, 31 records had public resources and 13 had none located. This round expanded benchmark and dataset links. Latest states are recorded under each paper's `resource_status`.

The eight 🌟 representative works were Code World Model, VideoCoCo, Code2Worlds, RoboGen, Code as Worlds, MPMWorlds, GIF-MCTS and World Programs. They represent persistent code worlds, code previs, dynamic simulation generation, generative environment learning, executable physical hypotheses, inverse-physics extrapolation, transition-program search and early world programs respectively. The selection reflects editorial representative roles, independent of citation ranks or claims of historical classic status for recent works.

## References

- [Awesome Interactive World Model](https://github.com/EasonTuT/Awesome-Interactive-World-Model)
- [arXiv API user manual](https://info.arxiv.org/help/api/user-manual.html)
- [StreamRender-H3 official blog](https://nvlabs.github.io/Sana/Sol-Engine/StreamRender-H3/)
- [Code Video Model official report](https://code-video-model.github.io/tech_report.pdf)
