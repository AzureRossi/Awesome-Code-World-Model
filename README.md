<div align="center">
<h1>Awesome Code World Model</h1>
<p><b>Executable worlds and code-based explanations of worlds.</b></p>
<img src="site/banner.svg" width="100%" alt="Awesome Code World Model research map: code constructs worlds and explains observations.">
<p><a href="https://luocfprime.github.io/Awesome-Code-World-Model/"><img src="site/browse.svg" width="248" height="40" alt="Open the research library"></a></p>
<p><b>317 papers &amp; projects</b> · <b>97 benchmark protocols</b> · <b>30 datasets</b><br>Collection updated 2026-12-19</p>
<p>Original project: <a href="https://github.com/AzureRossi/Awesome-Code-World-Model">AzureRossi/Awesome-Code-World-Model</a> · Library and contributions on this fork: <a href="https://github.com/luocfprime/Awesome-Code-World-Model">luocfprime/Awesome-Code-World-Model</a>.</p>
<p><a href="https://luocfprime.github.io/Awesome-Code-World-Model/">Discovery</a> · <a href="https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy">Taxonomy</a> · <a href="docs/benchmarks.md">Benchmark Atlas</a> · <a href="https://luocfprime.github.io/Awesome-Code-World-Model/index.json">Data index</a> · <a href="https://luocfprime.github.io/Awesome-Code-World-Model/llms.txt">Agent guide</a> · <a href="CONTRIBUTING.md">Contribute</a></p>
</div>

## Two ways to explore

- **[Discovery](https://luocfprime.github.io/Awesome-Code-World-Model/)** includes every human-approved work. Search by title, authors, resource availability or recorded technical facts; browse papers, protocols and datasets independently. [Complete static collection](#discovery).
- **[Taxonomy](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy)** offers selected reading on Generation and Understanding, with Benchmarks, Datasets and Surveys as separate entry points. Each node explains its scope and reading choices. [Static taxonomy](#taxonomy) · [Research guide](docs/taxonomy.md).

## Research and submit with an agent

[Agent guide](https://luocfprime.github.io/Awesome-Code-World-Model/llms.txt) · [Query skill](.agents/skills/query-papers/SKILL.md)

```text
Read https://luocfprime.github.io/Awesome-Code-World-Model/llms.txt. Which works provide publicly accessible training
data? Search both `dataset_access:public dataset_purpose:training` and
`dataset_release_access:public dataset_release_purpose:training`. Inspect
broader candidates when structured coverage is sparse. Return unique paper IDs,
primary sources, exact query predicates and their reviewed coverage.
```

**Submitting a work?** Start with the [add-paper skill](.agents/skills/add-paper/SKILL.md).

```text
Read the add-paper skill. Check my paper and official links, prepare the record,
and show me uncertainties and any optional reading nodes before submitting a PR.
```

A maintainer reviews the facts and any requested [module confirmations](CONTRIBUTING.md#confirm-technical-modules). Taxonomy membership is optional.

[Suggest a paper with one link](https://github.com/luocfprime/Awesome-Code-World-Model/issues/new?template=quick.yml) · [Independent review](.agents/skills/review-paper/SKILL.md) · [Contribution guide](CONTRIBUTING.md)

<a id="news-updates"></a>

## News & updates

[RSS](https://luocfprime.github.io/Awesome-Code-World-Model/feed.xml) · [JSON Feed](https://luocfprime.github.io/Awesome-Code-World-Model/feed.json) · [Collection news (JSON)](https://luocfprime.github.io/Awesome-Code-World-Model/news.json)

📰 **[2026-12-22] Paper subscriptions and incremental discovery** — Subscribe to approved paper additions and significant updates through RSS or JSON Feed. Maintainers can scan five arXiv categories and prepare evidence-backed drafts locally.

🔎 **[2026-12-21] Technical evidence review and reproducible queries** — Technical modules support explicit independent confirmation and renewed review when covered facts change. Shared queries preserve exact dataset and evaluation bindings in browser and CLI exports. An incremental enrichment workflow identifies gaps and checks evidence-backed draft corrections against the full catalog.

<details>
<summary>Earlier collection updates</summary>

🧭 **[2026-12-21] Discovery and Taxonomy** — Discovery includes the complete human-reviewed collection, regardless of reading placement. Taxonomy organizes selected works by research questions, with object-level benchmark and dataset membership and independent surveys. The build publishes vocabulary, curation and stable object indexes.

📝 **[2026-12-20] Agent-assisted submissions, independent review and approval** — Query the local catalog without rebuilding it. Submit a draft PR or suggest a source link, receive revision-bound automated evidence review, and let an authorized maintainer approve the work.

🗂️ **[2026-12-20] Unified research data architecture** — All 317 works now use permanent YAML cards with ordered publication histories, referenced resources, compact formatting and schema-guided draft intake. Taxonomy and editorial updates have YAML sources; the build publishes the current JSON Schema and data interfaces. Search, exports and citations use the current model, with human review required for new research facts.

📖 **[2026-12-20] Documentation and agent guides** — Published a unified taxonomy, data guide and generated Benchmark Atlas, with task-specific contribution skills and a consolidated maintenance guide. The public update history is available as news.json.

🧭 **[2026-12-20] Research library V2** — The configurable paper list and table share structured search, display presets, paper comparisons and reproducible exports. A compact index and individual paper records support agent queries, with optional evidence-scoped technical modules for incremental review. YAML schema modules generate a standard JSON Schema. Paper records, primary categories and source verification are preserved.

📚 **[2026-12-19] December literature & resource refresh** — Added 14 source-checked works, bringing the collection to 317 papers and 97 benchmark suites. Highlights include WorldMax, WorldScape 3.0, EdenLive, AHa-3D, Humanoid World, RobotArena∞ 360, InSpatio-R2S2R and the agent-written ACEMD engine. Updated WorldRender training data, gated LoRA and Memory Benchmark releases, PrevisWorld evaluation definitions, CoCode World Data and obsolete resource URLs.

🧭 **[2026-12-19] Research library and taxonomy refresh** — The 303-paper collection (94 benchmark suites) now uses 18 research categories and seven comparison dimensions. Streaming appears in related perspectives and infrastructure indexes, with optional delivery metadata. The library adds reading-path browsing, dataset comparison, resource badges and repository-star sorting.

📚 **[2026-12-08] December Research Update** — Added 91 papers, bringing the collection to 261 entries and 81 benchmark protocols. Highlights include 🌟 PrevisWorld, 🌟 WorldRender, CodingDINO, ProxyGenBench, FrontierVideo, CineCoder, CodeArtist, Code2RSI, FastCWM, MemCWM, CS:WM and two surveys of code world models and generative renderers.

🧭 **[2026-12-08] Taxonomy Refinement** — Expanded the taxonomy to 19 categories by research bottleneck and tightened cross-listing criteria. Added Code as supervision (🌟 PhysOPSD), Appearance memory & revisits, Code-directed video & previs, Game & interactive world authoring, Scientific & engineering simulation, Real-to-sim & system identification and Surveys. Original category IDs and anchors are preserved. 🌟 MAVE marks footage-to-previs reconstruction. Added focused reading paths, a dedicated dataset index and task-grouped benchmark listings.

📚 **[2026-11-24] November Research Update** — Added 110 works (109 papers and Spoken World), bringing the collection to 170 entries and 55 benchmark protocols. Includes Code World Model 2.0, CodeReel, Game2Player, GTAGym, PhysOPSD, WorldDraft and Wizard, alongside recent work and earlier omissions across the existing categories.

🔎 **[2026-11-24] Primary Sources & Resource Refresh** — WorldStream now links its formal arXiv paper. 3DCodeVerse links its current dataset and code showcase. Resource checks distinguish released implementations, evaluation-only code and announcement repositories. Original categories and domains are retained.

🧭 **[2026-11-23] Website Rebuild** — Introduced a responsive static research library with a shared paper list, searchable views, shareable query links, comparisons and citations. Existing query links and benchmark entry points remain compatible.

📚 **[2026-10-23] Two New Papers** — Added HARMONY for single-image scene reconstruction and VibeWorlding for 3D world construction.

🧭 **[2026-10-23] Research Map & README Refresh** — Separated interaction from streaming delivery; narrowed executable verification to methods, with benchmarks indexed by task. Refreshed the visual research map and compact reading index. All 58 records are retained.

📊 **[2026-10-21] Benchmark Atlas & Infrastructure** — Added 14 works, including 4DCodeBench, BVB, BlenderWorld, PhysCodeGym, PhySimCode, ExeWorldBench, WorldStream and H3 Streaming VAE Decoder. Named benchmark suites now have task, artifact and evaluation indexes; 3DCodeVerse data and harness resources are linked.

🔥 **[2026-10-21] Initial Collection** — 44 papers and projects covering Code World Model (generation) and Code as Model (understanding), including earlier foundations and the latest October releases.

🗂️ **[2026-10-21] Research Taxonomy** — Nine core research categories, two related perspectives, and seven comparison dimensions. Representative works are highlighted with 🌟.

🤖 **[2026-10-21] Daily Discovery Prototype** — Daily arXiv and GitHub discovery is implemented as a candidate-review workflow. Automated promotion and a full literature-review agent remain future work.

</details>

<a id="recent-paper-updates"></a>

## Recent papers

[2026-12-17] ✅ [DriveMirror: Benchmarking Executable Driving Scene Construction from Video and Language](https://arxiv.org/abs/2612.29442)

[2026-12-16] ✅ [WorldMax: Agentic Long Video Generation from a Code World](https://arxiv.org/abs/2612.25832)

[2026-12-16] ✅ [Narcissus: Any-Video, Any-Robot Real-to-Sim for Sim-to-Real Agent Evolution](https://arxiv.org/abs/2612.26114)

[2026-12-16] ✅ [Image to Code to Image: Bridging the Photorealism Gap with Coding Agent Harness](https://arxiv.org/abs/2612.27210)

[2026-12-16] ✅ [AuraWorld: An Agent Harness for Self-Evolving Code to World](https://arxiv.org/abs/2612.26709)

[2026-12-16] ✅ [3DSceneBench: Can Coding Agents Build Functional and Versatile 3D Worlds?](https://arxiv.org/abs/2612.25847)

<a id="taxonomy"></a>

## Taxonomy

Selected research questions and reading choices. A work can belong to several nodes or remain only in Discovery. Node counts include descendants and deduplicate paper or object IDs. Directions for protocols and datasets refer to the specific object; the cross-direction shortcut is their derived intersection.

<a id="tab-generation"></a>

### Generation

[Browse this tab](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation)

<a id="node-interactive-worlds"></a>

#### Interactive Worlds

How is a persistent world constructed and controlled?

Distinguish executable state and consequences from video plausibility and mere compilation.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=interactive-worlds) · 4 unique works

<a id="node-persistent-state-rules"></a>

##### Persistent State & Rules

Who owns state, rules and consequences outside the current view?

The renderer alone does not establish persistent state or interaction.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=persistent-state-rules) · 3 unique works
- [Code World Model](#paper-code-world-model) — Persistent world state with proxy-conditioned generative observations
- [Programmable World Model](#paper-programmable-world-model) — Explicit global state, including off-screen entities and non-visual attributes, decoupled from observation generation
- [Matrix-Game 4.0](#paper-matrix-game-4) — Executable game harness plus real-time video renderer, judged by key-to-display latency rather than throughput alone

<a id="node-game-authoring-playability"></a>

##### Game Authoring & Playability

Does the generated program play and respond as intended?

Successful compilation is not sufficient evidence of playability.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=game-authoring-playability) · 1 unique works
- [CEGame-Bench](#paper-cegame-bench) — Real-input play across five production engines separates successful builds from shippable games

<a id="node-code-guided-visual-generation"></a>

#### Code-Guided Visual Generation

How does code control the generation of visual observations?

Separate planning, proxy interpretation and appearance retention; speed is a delivery property.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=code-guided-visual-generation) · 11 unique works

<a id="node-video-planning-previsualization"></a>

##### Video Planning & Previsualization

Can layout and motion be planned in executable form before rendering?

Planning correctness and final video quality are distinct.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=video-planning-previsualization) · 5 unique works
- [VideoCoCo](#paper-videococo) — Executable Blender code as process-level chain of thought
- [Code Video Model](#paper-code-video-model) — An executable previs separates structure planning from the subsequent appearance synthesis.
- [PrevisWorld](#paper-previsworld) — Multi-level 3D previs benchmark that disentangles agentic video pipelines
- [VibePrevisBench](#paper-vibeprevisbench) — Pairs executable scene checks with rendered-video assessment, useful for tracing planning failures.
- [ClayBench](#paper-claybench) — Separates planning errors in clay video from errors introduced by the final renderer.

<a id="node-proxy-conditioned-rendering"></a>

##### Proxy-conditioned Rendering

How faithfully do learned renderers realize program-controlled structure?

Proxy rendering does not establish the world transition model.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=proxy-conditioned-rendering) · 5 unique works
- [SolarRenderer](#paper-solarrenderer) — One few-step renderer for arbitrary structural representations, generalizing to unseen proxy types
- [WorldRender](#paper-worldrender) — Multi-fidelity, multi-modal paired proxy–video data for training generative renderers
- [Code World Model 2.0 / Invoker-Render](#paper-code-world-model-2) — Illustrates a reusable proxy-conditioned renderer paired with an offline world-creation workflow.
- [AnyGameRenderer](#paper-anygamerenderer) — Entity-consistent generative rendering of agent-built game footage across genres, with an entity-level benchmark
- [StreamRender-H3](#paper-streamrender-h3) — Fixed-timestep engine state streamed as semantic maps into a two-step causal diffusion renderer

<a id="node-appearance-persistence-revisits"></a>

##### Appearance Persistence & Revisits

What preserves surface appearance when a view is revisited?

Persistent executable state and appearance persistence need separate evidence.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=appearance-persistence-revisits) · 2 unique works
- [Eidetic Code World Model / Paintress](#paper-eidetic-cwm) — Explicit 3D Gaussian appearance memory beside the code proxy, with return-view evaluation (Expedition-33)
- [WorldRender](#paper-worldrender) — Geometry-guided rendering and paired revisit sequences explicitly target appearance retention.

<a id="node-simulation"></a>

#### Simulation

How are executable physical and scientific simulations constructed?

Differentiate plausible motion, engine readiness and validated numerical results.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=simulation) · 8 unique works

<a id="node-physical-scene-simulation"></a>

##### Physical Scene Simulation

Can a constructed scene execute with physical mechanisms?

Visual similarity does not prove contact, joint or simulator correctness.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=physical-scene-simulation) · 5 unique works
- [Code2Worlds](#paper-code2worlds) — Language-to-code generation of dynamic 4D worlds
- [SimWorlds](#paper-simworlds) — Construction-stage runtime inspection reveals errors that rendered appearance alone misses.
- [Text2Sim](#paper-text2sim) — Illustrates program repair for several distinct physical mechanisms in an executable simulator.
- [WorldAgent](#paper-worldagent) — Links failed physical and geometric obligations to targeted construction edits.
- [Code2Worlds-2](#paper-code2worlds-2) — Moves from visual scene programs to simulator-loadable physical scenes.

<a id="node-scientific-engineering-simulation"></a>

##### Scientific & Engineering Simulation

Does generated simulation code produce numerically valid results?

Distinguish solver construction from recovering physical laws from observations.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=scientific-engineering-simulation) · 3 unique works
- [GPUPhysBench](#paper-gpuphysbench) — Separates numerical correctness and runtime in generated GPU physics solvers
- [Validated Multi-Physics Workflows](#paper-validated-multiphysics) — Representative execution-grounded scientific simulation workflow with deterministic construction and domain validation
- [WorldSolver](#paper-worldsolver) — Completing numerical solvers in a fixed scaffold clarifies the solver-implementation layer.

<a id="node-scene-asset-programs"></a>

#### Scene & Asset Programs

Can assets and scenes be edited, composed and loaded?

Generating a visual proxy alone is insufficient for membership.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=scene-asset-programs) · 2 unique works
- [SceneCraft (Blender code)](#paper-scenecraft) — Early LLM agent compiling scene graphs into Blender scene programs with library learning
- [BlenderGym](#paper-blendergym) — Early benchmark for code-based 3D graphics editing against target images

<a id="node-learning-executable-worlds"></a>

#### Learning from Executable Worlds

How do executable worlds support learning systems?

Separate policy training environments from exact program-generated supervision.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=learning-executable-worlds) · 8 unique works

<a id="node-agent-environments-curricula"></a>

##### Agent Environments & Curricula

Can generated environments and learner feedback improve subsequent policies?

A static visual corpus alone does not establish a curriculum.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=agent-environments-curricula) · 4 unique works
- [RoboGen](#paper-robogen) — The propose–generate–learn loop for generative simulation
- [FactorSim](#paper-factorsim) — Useful for studying how simulator structure supports policy transfer.
- [SimWorld Studio](#paper-simworld-studio) — Learner feedback shapes later generated environments, rather than just improving static scenes.
- [AgentGarten](#paper-agentgarten) — Connects procedural environment experience with iterative agent learning across backends.

<a id="node-program-derived-supervision"></a>

##### Program-derived Supervision

What labels, rewards or privileged context do executable programs provide?

Distinguish program-derived supervision from ordinary visual training.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=program-derived-supervision) · 4 unique works
- [PhysOPSD](#paper-physopsd) — Verified simulation programs as privileged context for distilling physics into video models
- [World-Time Compute](#paper-world-time-compute) — Shows how independently checked programs can generate trajectory supervision.
- [PhysEvolve](#paper-physevolve) — Links program-driven counterfactual supervision with policy and curriculum updates.
- [Spatial-Zero](#paper-spatial-zero) — Uses executable multi-view scene programs to obtain geometry-checked spatial supervision.

<a id="tab-understanding"></a>

### Understanding

[Browse this tab](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding)

<a id="node-world-reconstruction"></a>

#### World Reconstruction

Which executable representation explains the observed world?

Reproducing a view and recovering a physical mechanism require different evidence.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=world-reconstruction) · 6 unique works

<a id="node-inverse-graphics"></a>

##### Inverse Graphics

Can a program reconstruct editable geometry, motion and camera?

Observation similarity does not establish physical laws.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=inverse-graphics) · 3 unique works
- [BVB / Blender-VideoBench](#paper-bvb) — Tests video understanding by programmatic reconstruction as animated Blender scenes
- [MAVE](#paper-mave) — Film shots → editable 3D blockouts, closing the loop from footage back to previs
- [CodingDINO](#paper-codingdino) — Uses executable programs as reconstructive hypotheses, linking render consistency with program validity.

<a id="node-real-to-sim-identification"></a>

##### Real-to-Sim & System Identification

Which mechanisms and parameters account for observed behavior?

Evaluate extrapolation and intervention independently of visual fidelity.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=real-to-sim-identification) · 3 unique works
- [MPMWorlds](#paper-mpmworlds) — Code vs. video diffusion for inverse physics and stable extrapolation
- [Video2World](#paper-video2world) — Video-to-simulation as an end-to-end coding task; visual fidelity and embodied interaction success can diverge
- [NeoWorld-3](#paper-neoworld-3) — Connects visually inferred physical programs to real-robot transfer.

<a id="node-executable-reasoning"></a>

#### Executable Reasoning

Does executing a hypothesis support a quantitative or counterfactual answer?

The executed representation must support reasoning evidence.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=executable-reasoning) · 1 unique works
- [Code as Worlds](#paper-code-as-worlds) — Executable world hypotheses for quantitative physical reasoning

<a id="node-rule-induction"></a>

#### Rule Induction

How are executable transition rules or mechanisms recovered?

Distinguish recovering a transition model from applying it in a planner.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=rule-induction) · 2 unique works
- [GIF-MCTS / CWMB](#paper-gif-mcts) — Generate, Improve and Fix search synthesizes Python transition rules from descriptions and trajectories.
- [PhySimCode](#paper-physimcode) — Video and an engine identifier are used to infer physical laws and parameters as executable simulation code.

<a id="node-planning-world-models"></a>

#### Planning with World Models

How does an executable transition model support decision-making?

Planning utility requires use of a transition model; a syntactic program alone is insufficient.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=planning-world-models) · 2 unique works
- [World Programs](#paper-world-programs) — Early world-program formulation for compositional planning
- [GIF-MCTS / CWMB](#paper-gif-mcts) — Program-synthesis search for executable transition models

<a id="node-executable-verification"></a>

#### Executable Verification

Which executable checks can support or reject a world hypothesis?

Verification outcomes retain their tested scope; broad success cannot be assumed.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=executable-verification) · 2 unique works
- [SimAudit](#paper-simaudit) — Targeted executable probes expose false acceptance and rejection by benchmark success checkers
- [VeriPhy](#paper-veriphy) — Typed executable obligations and provenance-bearing measurements support auditable physical judgments

<a id="tab-benchmarks"></a>

### Benchmarks

[Browse this tab](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks)

<a id="node-benchmarks-generation"></a>

#### Generation

What must the system create, edit, execute or render?

Direction is determined by the protocol input, required output and success criterion.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmarks-generation) · 10 protocols · 10 unique works · Generation

<a id="node-benchmark-game-interaction"></a>

##### Playable Worlds

Does a submitted world execute and respond under real input?

A build score does not establish playability.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-game-interaction) · 2 protocols · 2 unique works · Generation
- [CEGame-Bench](docs/benchmarks.md#benchmark-cegame-bench--benchmark-cegame-bench) — The protocol supplies an empty project and design document and scores real-input play and persistence.
- [CombatStateBench](docs/benchmarks.md#benchmark-programmable-world-model--benchmark-combatstatebench) — The protocol evaluates entity count and state fidelity in a generated interactive visual world.

<a id="node-benchmark-rendering"></a>

##### Proxy-guided Video and Revisits

Does generated video follow a proxy and preserve appearance?

Renderer fidelity, appearance recurrence and executable dynamics remain distinct.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-rendering) · 5 protocols · 5 unique works · Generation
- [WorldRender appearance-memory benchmark](docs/benchmarks.md#benchmark-worldrender--benchmark-worldrender-appearance-memory-benchmark) — The appearance-memory protocol generates video under proxy controls and scores repeated views separately.
- [Expedition-33](docs/benchmarks.md#benchmark-eidetic-cwm--benchmark-expedition-33) — Expedition-33 evaluates return-view appearance using an explicit memory system.
- [PrevisWorld](docs/benchmarks.md#benchmark-previsworld--benchmark-previsworld) — The protocol traces task requirements from executable previs to final generated video.
- [VibePrevisBench](docs/benchmarks.md#benchmark-vibeprevisbench--benchmark-vibeprevisbench) — Executable Blender scene checks are separate from rendered-video assessment.
- [ClayBench](docs/benchmarks.md#benchmark-claybench--benchmark-claybench) — The protocol separately tests clay-video planning and final output.

<a id="node-benchmark-solver-construction"></a>

##### Physical and Numerical Construction

Does submitted simulator code run and satisfy the specified checks?

Correct implementation does not establish physical-law recovery.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-solver-construction) · 3 protocols · 3 unique works · Generation
- [GPUPhysBench](docs/benchmarks.md#benchmark-gpuphysbench--benchmark-gpuphysbench) — Specified GPU physics coding tasks return implementations checked for numerical correctness and runtime.
- [WorldSolver](docs/benchmarks.md#benchmark-worldsolver--benchmark-worldsolver) — A frozen solver scaffold receives generated numerical implementations, then runs hidden evaluation.
- [SimCode4D](docs/benchmarks.md#benchmark-code2worlds-2--benchmark-simcode4d) — SimCode4D evaluates simulator-ready executable dynamic scenes.

<a id="node-benchmarks-understanding"></a>

#### Understanding

What executable representation or law must the system recover?

Direction follows the specific protocol, not the paper category.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmarks-understanding) · 7 protocols · 7 unique works · Understanding

<a id="node-benchmark-inverse-graphics"></a>

##### Observation Reconstruction

Can observations become editable scenes with preserved structure?

Visual reconstruction alone does not establish contact or intervention behavior.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-inverse-graphics) · 3 protocols · 3 unique works · Understanding
- [BVB / Blender-VideoBench](docs/benchmarks.md#benchmark-bvb--benchmark-bvb-blender-videobench) — Video frames are converted into animated scenes and scored for retained spatiotemporal facts.
- [MAVEBench](docs/benchmarks.md#benchmark-mave--benchmark-mavebench) — Film-shot reconstruction is evaluated for camera movement, layout and character blocking.
- [HARMONY300](docs/benchmarks.md#benchmark-harmony--benchmark-harmony300) — Single-image inputs yield compositional scenes, tested on appearance and available geometry ground truth.

<a id="node-benchmark-physical-identification"></a>

##### Physical Identification

Can observed motion reveal executable physical mechanisms?

Parameter recovery, future extrapolation and embodied success are distinct.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-physical-identification) · 4 protocols · 4 unique works · Understanding
- [PhySimCode](docs/benchmarks.md#benchmark-physimcode--benchmark-physimcode) — Video and engine identifier must yield runnable Python plus physical laws and parameters.
- [MPMWorlds](docs/benchmarks.md#benchmark-mpmworlds--benchmark-mpmworlds) — The protocol separates parameter and geometry inference from future physical extrapolation.
- [Video2World](docs/benchmarks.md#benchmark-video2world--benchmark-video2world) — Video inputs yield simulation scenes, physical settings and robot behavior.
- [3DSceneBench](docs/benchmarks.md#benchmark-3dscenebench--benchmark-3dscenebench) — Multi-view observations are reconstructed into one room scene; hidden tests evaluate objects and tasks.

<a id="tab-datasets"></a>

### Datasets

[Browse this tab](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets)

<a id="node-datasets-generation"></a>

#### Generation

Which corpora provide programs, signals and observations for constructing worlds?

Dataset access and release extent remain separate; paired observations do not prove a reverse task.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=datasets-generation) · 5 datasets · 4 unique works · Generation

<a id="node-generation-paired-data"></a>

##### Paired Proxy and Observation Data

Which control signals are paired with generated target observations?

Separate full training corpora, auxiliary modalities and evaluation-only releases.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=generation-paired-data) · 2 datasets · 2 unique works · Generation

<a id="node-worldrender-main-training-data"></a>

###### Main Proxy–Video Training Corpus

Which observations are paired with program-built rendering proxies?

The main training corpus has its own identity; auxiliary and evaluation resources are separate.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=worldrender-main-training-data) · 1 datasets · 1 unique works · Generation
- [WorldRender main training dataset](#dataset-worldrender--dataset-worldrender-main-training-dataset) — The main training dataset pairs aligned program-built proxies with RGB observations.

<a id="node-paired-multiview-data"></a>

###### Paired Multi-view Observations

Can training clips preserve alignment across simultaneous viewpoints?

Paired-view training resources do not establish all possible downstream uses.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=paired-multiview-data) · 1 datasets · 1 unique works · Generation
- [CoCode World Data](#dataset-cocode-world--dataset-cocode-world-data) — The dataset documents 5,000 paired dual-view proxy and target training clips.

<a id="node-generation-rendering-evaluation-data"></a>

##### Rendering Evaluation Data

Which released data evaluate generation fidelity and appearance persistence?

Evaluation-only material is not evidence of training-data access.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=generation-rendering-evaluation-data) · 2 datasets · 2 unique works · Generation
- [WorldRender Memory Benchmark](#dataset-worldrender--dataset-worldrender-memory-benchmark) — This specific evaluation release supplies cross-view and same-pose revisit sequences.
- [PrevisWorld evaluation definitions and rubrics](#dataset-previsworld--dataset-previsworld-evaluation-definitions-and-rubrics) — Public evaluation definitions and rubrics correspond to proxy-conditioned video-production tasks; source media are not bundled.

<a id="node-generation-executable-corpora"></a>

##### Executable Program Corpora

Which reusable programs support construction of editable assets?

Program counts and code-condition pairs use different units.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=generation-executable-corpora) · 1 datasets · 1 unique works · Generation
- [3DCodeVerse-2M](#dataset-3dcodeverse--dataset-3dcodeverse-2m) — The corpus contains executable programs and corresponding conditions, distinct from held-out evaluation splits.

<a id="node-datasets-understanding"></a>

#### Understanding

Which observations and references support reconstruction or mechanism recovery?

Membership follows the recorded use and object extent.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=datasets-understanding) · 5 datasets · 4 unique works · Understanding

<a id="node-understanding-physical-observation-data"></a>

##### Physical Observation and Evaluation Data

Which observations support identification of simulator mechanisms?

Distinguish the full described corpus, released evaluation subset and their actual access.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=understanding-physical-observation-data) · 2 datasets · 2 unique works · Understanding
- [PhySimCode public evaluation release](#dataset-physimcode--dataset-physimcode-public-evaluation-release) — 2,430 released evaluation videos across 162 phenomena support physical-law and parameter recovery.
- [MPMWorlds](#dataset-mpmworlds--dataset-mpmworlds) — The documented corpus supports inverse parameter and geometry inference in the 2D MPM setting.

<a id="node-understanding-scene-observation-data"></a>

##### Scene Observation Data

Which datasets support observation-driven scene reconstruction?

Keep a released subset distinct from the full benchmark.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=understanding-scene-observation-data) · 3 datasets · 2 unique works · Understanding
- [HARMONY300](#dataset-harmony--dataset-harmony300) — Reference indoor images and available synthetic ground truth assess compositional reconstruction.
- [3DSceneBench (full benchmark)](#dataset-3dscenebench--dataset-3dscenebench-full-benchmark) — The complete benchmark documents multi-view room reconstruction and hidden object checks.
- [3DSceneBench-mini](#dataset-3dscenebench--dataset-3dscenebench-mini) — The documented seven-scene public subset retains its own identity.

<a id="tab-surveys"></a>

### Surveys

[Browse this tab](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys)

<a id="node-survey-cwm-survey"></a>

#### Code Responsibilities

How does the survey distinguish responsibilities assigned to executable code?

The review uses its own six-role organization and illustrative cases, not a ranked system list.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-cwm-survey) · 1 unique works
- [CWM Survey](#paper-cwm-survey) — Organizes code world models by six responsibilities assigned to code versus learned generators

<a id="node-survey-generative-renderers-survey"></a>

#### Upstream Specifications and Rendering

How does the survey organize conditions from text to program-based proxies?

It discusses proxy interpretation, training and streaming; its topics are not implementations by the survey authors.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-generative-renderers-survey) · 1 unique works
- [Generative Renderers Survey](#paper-generative-renderers-survey) — Provides a specification-oriented reading perspective that distinguishes types of upstream conditions.

<a id="node-survey-coding2anything"></a>

#### Code as a Production Interface

How does generated code support media, interactive worlds, software and physical tasks?

The survey discusses execution and revisions across domains; inclusion here does not classify it as a method.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-coding2anything) · 1 unique works
- [Coding2Anything](#paper-coding2anything) — Offers a cross-domain view of code as a production and revision interface.

<a id="node-survey-agentic-graphics-survey"></a>

#### Graphics Agents

How does the survey organize agentic creation, inspection and revision of graphics?

Discussion of physics and evaluation does not itself establish an implemented model.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-agentic-graphics-survey) · 1 unique works
- [Agentic Computer Graphics](#paper-agentic-graphics-survey) — Organizes graphics-agent work around creation, inspection and revision, including physical checks.

<a id="node-survey-neurosymbolic-graphics-survey"></a>

#### Neurosymbolic Graphics Programs

How does the survey organize neural inference and generation of executable graphics programs?

The focus is program construction and editing, including shapes and materials.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-neurosymbolic-graphics-survey) · 1 unique works
- [Neurosymbolic Graphics Survey](#paper-neurosymbolic-graphics-survey) — Useful for comparing how executable shape and material programs are inferred and generated.

<a id="node-survey-planning-formalizers-survey"></a>

#### Formal Planning Models

How does the survey organize the construction and repair of planning formalizations?

Formal semantics and planner validation are distinct from learned-world-model implementations.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-planning-formalizers-survey) · 1 unique works
- [LLMs as Planning Formalizers](#paper-planning-formalizers-survey) — Provides a formal-model perspective on learning, repairing and testing planning representations.

<a id="node-survey-3d-coding-survey"></a>

#### Executable 3D Representations

How does the survey organize executable representations of geometry, assets and world transitions?

The review discusses editability; its topics should not become method-level facts.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-3d-coding-survey) · 1 unique works
- [3D Coding Survey](#paper-3d-coding-survey) — Treats geometric and dynamic executable representations alongside editability.

<a id="node-survey-csg-recovery-survey"></a>

#### Constructive Solid Geometry Recovery

How are programs recovered from observed point clouds and meshes?

The survey focuses on CSG recovery and executable Boolean construction.

[Browse node](https://luocfprime.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-csg-recovery-survey) · 1 unique works
- [CSG Reconstruction Survey](#paper-csg-recovery-survey) — Uses CSG program recovery as a focused review of reconstructive program synthesis.

<a id="discovery"></a>

## Discovery

All 317 verified papers and projects, ordered by first public date. Paper IDs, dataset IDs and protocol IDs are permanent. Resource symbols indicate indexed public-facing links or resources not found during review; consult the underlying evidence for access, release scope and licensing. Dates reflect the first public version; unconfirmed dates remain `Date TBC`.

<a id="paper-drivemirror"></a>

[2026-12] ✅ [DriveMirror: Benchmarking Executable Driving Scene Construction from Video and Language](https://arxiv.org/abs/2612.29442) · [Project](https://h-embodvis.github.io/DriveMirror/) · [Code](https://github.com/H-EmbodVis/DriveMirror) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/drivemirror.json)

Protocols: [DriveMirror](docs/benchmarks.md#benchmark-drivemirror--benchmark-drivemirror)

<a id="paper-worldmax"></a>

[2026-12] ✅ [WorldMax: Agentic Long Video Generation from a Code World](https://arxiv.org/abs/2612.25832) · [Code](https://github.com/jankinf/WorldMax) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldmax.json)

<a id="paper-narcissus"></a>

[2026-12] ✅ [Narcissus: Any-Video, Any-Robot Real-to-Sim for Sim-to-Real Agent Evolution](https://arxiv.org/abs/2612.26114) · [Project](https://jin-cao-tma.github.io/narcissus/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/narcissus.json)

<a id="paper-cevr"></a>

[2026-12] ✅ [Image to Code to Image: Bridging the Photorealism Gap with Coding Agent Harness](https://arxiv.org/abs/2612.27210) · [Code](https://github.com/Jiacheng8/CEVR) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cevr.json)

<a id="paper-auraworld"></a>

[2026-12] ✅ [AuraWorld: An Agent Harness for Self-Evolving Code to World](https://arxiv.org/abs/2612.26709) · [Project](https://auraworld-project.github.io/) · [Code](https://github.com/NoizAI/AuraWorld) · [Weights](https://huggingface.co/NoizAI/AuraWorld) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/auraworld.json)

<a id="paper-3dscenebench"></a>

[2026-12] ✅ [3DSceneBench: Can Coding Agents Build Functional and Versatile 3D Worlds?](https://arxiv.org/abs/2612.25847) · [Project](https://pranalabs.github.io/3DSceneBench/) · [Code](https://github.com/PranaLabs/3DSceneBench) · [Data](https://hub.harborframework.com/orgs/pranalabs-ai-team/datasets/3dscenebench-mini) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3dscenebench.json)

<a id="dataset-3dscenebench--dataset-3dscenebench-full-benchmark"></a>

- Dataset: 3DSceneBench (full benchmark) — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3dscenebench.json)

<a id="dataset-3dscenebench--dataset-3dscenebench-mini"></a>

- Dataset: 3DSceneBench-mini — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3dscenebench.json)

Protocols: [3DSceneBench](docs/benchmarks.md#benchmark-3dscenebench--benchmark-3dscenebench)

<a id="paper-rehearsebot"></a>

[2026-12] ❌ [RehearseBot: Specification-Grounded Rehearsal in Physical Sandboxes for Agentic Manipulation](https://arxiv.org/abs/2612.24939) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/rehearsebot.json)

<a id="paper-foamrsi"></a>

[2026-12] ✅ [FoamRSI: Dual-level Harness Evolution for Agentic CFD Simulation in OpenFOAM](https://arxiv.org/abs/2612.23954) · [Code](https://github.com/XLearning-SCU/FoamRSI) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/foamrsi.json)

<a id="paper-film-world-model"></a>

[2026-12] ✅ [Film World Model: Films as Observations of Executable Worlds](https://arxiv.org/abs/2612.24488) · [Project](https://filmworldmodel.github.io) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/film-world-model.json)

Protocols: [SceneWorldBench](docs/benchmarks.md#benchmark-film-world-model--benchmark-sceneworldbench)

<a id="paper-design2real"></a>

[2026-12] ✅ [Design2Real: Programmable Indoor Walkthrough Video Generation from Floor Plans](https://arxiv.org/abs/2612.24569) · [Project](https://chenxi-song.github.io/design2real/) · [Code](https://github.com/Westlake-AGI-Lab/Design2Real) · [Weights](https://huggingface.co/Chenxis27/Design2Real) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/design2real.json)

<a id="paper-csvr"></a>

[2026-12] ✅ [CSVR: Code as a World Simulator, Video Models as Real-Time Renderers](https://arxiv.org/abs/2612.25010) · [Project](https://yisuanwang.github.io/CSVR/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/csvr.json)

<a id="paper-physagentgym"></a>

[2026-12] ✅ [PhysAgentGym: Physical-Law Verifiers for Training Small Code-Reasoning Agents](https://arxiv.org/abs/2612.23406) · [Project](https://lamawmouk.github.io/PhysAgentGym/) · [Code](https://github.com/lamawmouk/PhysAgentGym) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physagentgym.json)

Protocols: [PhysAgentGym](docs/benchmarks.md#benchmark-physagentgym--benchmark-physagentgym)

<a id="paper-jit-world"></a>

[2026-12] ✅ [Just-in-Time Worlds: An Agentic World Model That Grows Where You Go](https://arxiv.org/abs/2612.22951) · [Project](https://volcverse.github.io/JiT-World/) · [Code](https://github.com/TencentARC/JiT-World) · [Weights](https://huggingface.co/TencentARC/JiT-World) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/jit-world.json)

<a id="paper-inspatio-r2s2r"></a>

[2026-12] ✅ [InSpatio-R2S2R: An Open-Source Real-to-Sim-to-Real System for Learning Robot Manipulation from Simulation](https://arxiv.org/abs/2612.21930) · [Project](https://r2s2r.inspatio.com) · [Code](https://github.com/inspatio/InSpatio-R2S2R) · [Data](https://huggingface.co/datasets/inspatio/R2S2R) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/inspatio-r2s2r.json)

<a id="dataset-inspatio-r2s2r--dataset-inspatio-r2s2r-assets-and-demonstrations"></a>

- Dataset: InSpatio-R2S2R assets and demonstrations — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/inspatio-r2s2r.json)

<a id="paper-hidream-video"></a>

[2026-12] ✅ [HiDream Video: Advancing Physical and Causal Intelligence from Native Generation to Agentic, Programmable, and Interactive Worlds](https://arxiv.org/abs/2612.22396) · [Code](https://github.com/HiDream-ai/API-World) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/hidream-video.json)

Protocols: [API World Bench](docs/benchmarks.md#benchmark-hidream-video--benchmark-api-world-bench)

<a id="paper-4dcodearena"></a>

[2026-12] ❌ [4DCodeArena: Benchmarking Coding Agents for Executable 4D World Modeling](https://arxiv.org/abs/2612.22564) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/4dcodearena.json)

Protocols: [4DCodeArena](docs/benchmarks.md#benchmark-4dcodearena--benchmark-4dcodearena)

<a id="paper-evolvewm"></a>

[2026-12] ✅ [EvolveWM: Sustaining Continuous World State Evolution in World Models](https://arxiv.org/abs/2612.20739) · [Project](https://sanity2023.github.io/EvolveWM_Webpage/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/evolvewm.json)

<a id="paper-artilogic"></a>

[2026-12] ✅ [ArtiLogic: Manual-Grounded Generation of 3D Appliances with Physically Executable Logic](https://arxiv.org/abs/2612.20635) · [Project](https://jz-wu.github.io/artilogic/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/artilogic.json)

Protocols: [TINKER](docs/benchmarks.md#benchmark-artilogic--benchmark-tinker)

<a id="paper-caesr-bench"></a>

[2026-12] ✅ [CAESR-Bench: Benchmarking Coding Agents for Executable Scene Replication](https://arxiv.org/abs/2612.19738) · [Project](https://caesr-bench.github.io/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/caesr-bench.json)

Protocols: [CAESR-Bench](docs/benchmarks.md#benchmark-caesr-bench--benchmark-caesr-bench)

<a id="paper-physhow"></a>

[2026-12] ✅ [PhysHow: Grounding Procedural Knowledge into Physical Experience](https://arxiv.org/abs/2612.17324) · [Project](https://physhow.github.io/) · [Code](https://github.com/PhysHow/PhysHow) · [Data](https://huggingface.co/datasets/PhysHow/PhysHow-Studio) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physhow.json)

<a id="dataset-physhow--dataset-physhow-studio"></a>

- Dataset: PhysHow-Studio — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physhow.json)

Protocols: [PhysHow-Studio](docs/benchmarks.md#benchmark-physhow--benchmark-physhow-studio)

<a id="paper-physcoder"></a>

[2026-12] ✅ [PhysCoder: Monocular Video-to-Simulation via Agentic Algorithm Discovery](https://arxiv.org/abs/2612.16566) · [Project](https://davidfox-66.github.io/PhysCoder/) · [Code](https://github.com/davidfox-66/PhysCoder) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physcoder.json)

<a id="paper-agentic-video-motion-editing"></a>

[2026-12] ✅ [Agentic Video Motion Editing with Point Tracks](https://arxiv.org/abs/2612.17336) · [Project](https://agentic-video-motion-editing.github.io/) · [Code](https://github.com/cdfan0627/Agentic-Video-Motion-Editing) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/agentic-video-motion-editing.json)

<a id="paper-3d-coding-survey"></a>

[2026-12] ✅ [3D Coding: Foundations, Representations, Methods, Benchmarks, and Applications](https://arxiv.org/abs/2612.17181) · [Project](https://halley-lab.github.io/3d-coding/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3d-coding-survey.json)

<a id="paper-worldscape-3"></a>

[2026-12] ❌ [WorldScape 3.0: Reality-Grounded Agentic World Models for Open-Ended Interaction](https://arxiv.org/abs/2612.15307) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldscape-3.json)

<a id="paper-robotarena360"></a>

[2026-12] ✅ [RobotArena$\infty$ 360: Open-World Robot Evaluation with Simulation-Native Agentic Scoring](https://arxiv.org/abs/2612.15479) · [Project](https://robotarena360.github.io/) · [Code](https://github.com/pcseanlo/RobotArena360) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robotarena360.json)

Protocols: [RobotArena∞ 360](docs/benchmarks.md#benchmark-robotarena360--benchmark-robotarena-360)

<a id="paper-object-anchor"></a>

[2026-12] ✅ [Object Anchor: Scaling Instance-Centric Generative Video Rendering](https://arxiv.org/abs/2612.14777) · [Project](https://genuxtech.com/research/object-anchor/) · [Code](https://github.com/GenuX-Tech/ObjectAnchor) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/object-anchor.json)

<a id="paper-aha-3d"></a>

[2026-12] ✅ [AHa-3D: 3D-Based Feedback and Refinement Loop for Agentic Real2Sim](https://arxiv.org/abs/2612.15487) · [Project](https://kevinxu02.github.io/real2sim-indoor-site/aha3d/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/aha-3d.json)

<a id="paper-acemd-engine"></a>

[2026-12] ✅ [AI agents write the fastest GPU molecular dynamics engine](https://arxiv.org/abs/2612.15283) · [Code](https://github.com/acellera/acemd-engine) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/acemd-engine.json)

<a id="paper-robotdlss"></a>

[2026-12] ✅ [RobotDLSS: Sim-to-Real Rendering from Reference Images](https://arxiv.org/abs/2612.14021) · [Project](https://allenai.github.io/RobotDLSS/) · [Code](https://github.com/allenai/RobotDLSS) · [Weights](https://huggingface.co/allenai/RobotDLSS) · [Data](https://huggingface.co/datasets/allenai/RobotDLSS-MolmoSpaces) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robotdlss.json)

<a id="dataset-robotdlss--dataset-robotdlss-molmospaces"></a>

- Dataset: RobotDLSS-MolmoSpaces — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robotdlss.json)

<a id="paper-program2video"></a>

[2026-12] ✅ [Program2Video: Visual Programs as a Unified Vocabulary for Controllable Video Generation](https://arxiv.org/abs/2612.13678) · [Project](https://program2video.github.io/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/program2video.json)

Protocols: [Program2Video realistic scenes](docs/benchmarks.md#benchmark-program2video--benchmark-program2video-realistic-scenes) · [Program2Video motion graphics](docs/benchmarks.md#benchmark-program2video--benchmark-program2video-motion-graphics)

<a id="paper-worldrender"></a>

[2026-12] ✅ [WorldRender: A Multi-Modal and Multi-Fidelity Dataset for Proxy-Conditioned World Modeling](https://arxiv.org/abs/2612.11702) · [Project](https://luocfprime.github.io/WorldRender/) · [Code](https://github.com/TencentARC/WorldRender) · [Data](https://www.modelscope.cn/datasets/WorldRender-team/WorldRender) · [Data](https://huggingface.co/datasets/abc235/WorldRender-bench) · [Weights](https://huggingface.co/TencentARC/WorldRender) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldrender.json)

<a id="dataset-worldrender--dataset-worldrender-main-training-dataset"></a>

- Dataset: WorldRender main training dataset — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldrender.json)

<a id="dataset-worldrender--dataset-worldrender-aux"></a>

- Dataset: WorldRender-Aux — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldrender.json)

<a id="dataset-worldrender--dataset-worldrender-memory-benchmark"></a>

- Dataset: WorldRender Memory Benchmark — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldrender.json)

Protocols: [WorldRender appearance-memory benchmark](docs/benchmarks.md#benchmark-worldrender--benchmark-worldrender-appearance-memory-benchmark)

<a id="paper-unigamebench"></a>

[2026-12] ❌ [UniGameBench: Unified Benchmark for Diverse Game Generation with Fine-Grained Vision-Grounded Verification](https://arxiv.org/abs/2612.10323) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/unigamebench.json)

Protocols: [UniGameBench](docs/benchmarks.md#benchmark-unigamebench--benchmark-unigamebench)

<a id="paper-st-cwm"></a>

[2026-12] ✅ [From Editable Task Rules to Robot Videos: A Spatiotemporal Code World Model](https://arxiv.org/abs/2612.10326) · [Code](https://github.com/AricLau07/ST-CWM-A-Spatiotemporal-Code-World-Mode) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/st-cwm.json)

<a id="paper-scanrepair"></a>

[2026-12] ✅ [ScanRepair: Benchmarking Agentic Recovery of Missing Surfaces in LiDAR Scans](https://arxiv.org/abs/2612.10299) · [Project](https://chjx395.github.io/ScanRepair/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/scanrepair.json)

Protocols: [ScanRepair](docs/benchmarks.md#benchmark-scanrepair--benchmark-scanrepair)

<a id="paper-robocodeverse"></a>

[2026-12] ✅ [RoboCodeVerse: Scaling Sim-Verified Articulated Assets as Code for Robot Manipulation](https://arxiv.org/abs/2612.10470) · [Project](https://adonis-galaxy.github.io/RoboCodeVerse/) · [Code](https://github.com/Adonis-galaxy/RoboCodeVerse) · [Data](https://huggingface.co/datasets/RoboCodeVerse/RoboCodeVerse-assets) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robocodeverse.json)

<a id="dataset-robocodeverse--dataset-robocodeverse-assets"></a>

- Dataset: RoboCodeVerse assets — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robocodeverse.json)

<a id="paper-proxyeditor"></a>

[2026-12] ✅ [ProxyEditor: Learning Task-Agnostic Video Editing via Edit-Local Executable 3D Proxies](https://arxiv.org/abs/2612.10888) · [Project](https://yuanhong-zheng.github.io/proxyeditor/) · [Project](https://github.com/Yuanhong-Zheng/proxyeditor) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/proxyeditor.json)

<a id="paper-pagen"></a>

[2026-12] ✅ [PAGen: Policy-Aware Agentic 3D Scene Generation for Embodied Navigation](https://arxiv.org/abs/2612.10313) · [Project](https://doublebeta25.github.io/PAGen/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/pagen.json)

<a id="paper-mathes"></a>

[2026-12] ✅ [Mathes: Multi-Agent Tool Harness Framework with Evolving Strategies for Agentic Single-view 3D Reconstruction](https://arxiv.org/abs/2612.10899) · [Project](https://adamcwan.github.io/mathes-page/) · [Code](https://github.com/adamcwan/mathes) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/mathes.json)

Protocols: [Mathes-Bench](docs/benchmarks.md#benchmark-mathes--benchmark-mathes-bench)

<a id="paper-humanoid-world"></a>

[2026-12] ✅ [Humanoid World: A Comprehensive Benchmark for Humanoid Loco-Manipulation from Simulation to the Real World](https://arxiv.org/abs/2612.11498) · [Project](https://humanoidworld.github.io/) · [Code](https://github.com/NTUMARS/HumanoidWorld/) · [Data](https://huggingface.co/datasets/ntumars/HumanoidWorld) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/humanoid-world.json)

<a id="dataset-humanoid-world--dataset-humanoid-world-asset-collection"></a>

- Dataset: Humanoid World asset collection — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/humanoid-world.json)

Protocols: [Humanoid World](docs/benchmarks.md#benchmark-humanoid-world--benchmark-humanoid-world)

<a id="paper-holocode"></a>

[2026-12] ✅ [HoloCode: A Code-Centric Multi-Agent Framework for Image-to-3D Scene Generation](https://arxiv.org/abs/2612.11499) · [Project](https://holocode3d.github.io/) · [Code](https://github.com/holocode3d/HoloCode) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/holocode.json)

<a id="paper-edenlive"></a>

[2026-12] ✅ [EdenLive: Real-Time Generative Rendering from Any Visual Reference](https://arxiv.org/abs/2612.11880) · [Project](https://www.tripo3d.ai/research/project-eden) · [Code](https://github.com/VAST-AI-Research/EdenLive) · [Weights](https://huggingface.co/VAST-AI/EdenLive) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/edenlive.json)

<a id="paper-decompile-to-learn"></a>

[2026-12] ✅ [Decompile to Learn: Self-Improving 3D Agents via Skill Distillation from Long-Horizon Trajectories](https://arxiv.org/abs/2612.11310) · [Project](https://spatiaos.github.io/projects/decompile-to-learn/) · [Project](https://github.com/SpatiaOS/Decompile-to-Learn) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/decompile-to-learn.json)

<a id="paper-autosim"></a>

[2026-12] ❌ [Programmatic Discovery of Physical Dynamics](https://arxiv.org/abs/2612.11280) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/autosim.json)

<a id="paper-coding2anything"></a>

[2026-12] ❌ [Coding2Anything: Code as an Interface for Generation](https://arxiv.org/abs/2612.11844) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/coding2anything.json)

<a id="paper-harness4d"></a>

[2026-12] ❌ [Harness4D: Closed-Loop 4D Perception, Physical Verification, and Interaction-Specific Refinement for Agentic Monocular Real2Sim](https://arxiv.org/abs/2612.08678) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/harness4d.json)

<a id="paper-chemflowagent"></a>

[2026-12] ❌ [ChemFlowAgent: Expert-Audited, Skill-Grounded Multi-Agent Generation of Executable IDAES Chemical Process Simulations](https://arxiv.org/abs/2612.08634) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/chemflowagent.json)

<a id="paper-onto"></a>

[2026-12] ✅ [Being Before Seeing: Persistent Video Worlds on Geometric Scaffolds](https://arxiv.org/abs/2612.07009) · [Project](https://yihua7.github.io/OnTo-website/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/onto.json)

<a id="paper-elenav"></a>

[2026-12] ✅ [EleNav: Sim-to-Real Social Navigation in Dynamic Elevator Scenes with a Code World Model](https://arxiv.org/abs/2612.07016) · [Project](https://li-yitong.github.io/EleNav/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/elenav.json)

<a id="paper-codev"></a>

[2026-12] ✅ [CodeV: Taming Video Generation via Agentic Coding](https://arxiv.org/abs/2612.07890) · [Project](https://codev-project.github.io/) · [Code](https://github.com/robingg1/CodeV) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/codev.json)

<a id="paper-cap-generative"></a>

[2026-12] ❌ [Code-As-Policy Towards Agentic Generative Intelligence](https://arxiv.org/abs/2612.06940) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cap-generative.json)

<a id="paper-vidu-s3"></a>

[2026-12] ✅ [Vidu S3: Real-Time Interaction, Editing, and Code-Driven Gaming](https://arxiv.org/abs/2612.05429) · [Project](https://vidu.com/vidu-stream) · [Code](https://github.com/shengshu-ai/Vidu-S3) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/vidu-s3.json)

<a id="paper-trajphysbench"></a>

[2026-12] ❌ [TrajPhysBench: Simulation-Grounded, Trajectory-Level Evaluation of Physical Realism in Video Generation](https://arxiv.org/abs/2612.06538) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/trajphysbench.json)

Protocols: [TrajPhysBench](docs/benchmarks.md#benchmark-trajphysbench--benchmark-trajphysbench)

<a id="paper-prevision"></a>

[2026-12] ✅ [Predict the Product, Not the Observation: Product-Level World Models for Coding Agents](https://arxiv.org/abs/2612.04946) · [Code](https://github.com/SIMONLQY/PreVision) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/prevision.json)

<a id="paper-memcwm"></a>

[2026-12] ✅ [MemCWM: Memory for Revisits in Code World Models](https://arxiv.org/abs/2612.06486) · [Project](https://leduy99.github.io/MemCWM) · [Project](https://github.com/leduy99/MemCWM) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/memcwm.json)

<a id="paper-interplay"></a>

[2026-12] ✅ [InterPlay: Bridging Physical Simulation and Flexible Video Generation](https://arxiv.org/abs/2612.05419) · [Project](https://genintel.github.io/InterPlay/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/interplay.json)

<a id="paper-building-nyc-agents"></a>

[2026-12] ✅ [Building New York City with Agents](https://arxiv.org/abs/2612.07444) · [Project](https://kyleleey.github.io/city_agent_web/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/building-nyc-agents.json)

<a id="paper-unboundrun"></a>

[2026-12] ✅ [UnboundRun: Real-Time Endless Parkour Worlds with 3D Visibility-Guided Memory](https://arxiv.org/abs/2612.02942) · [Project](https://yeyinglab.github.io/UnboundRun/) · [Code](https://github.com/YeyingLab/UnboundRun) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/unboundrun.json)

Protocols: [Parkour-Revisit](docs/benchmarks.md#benchmark-unboundrun--benchmark-parkour-revisit)

<a id="paper-physvideo"></a>

[2026-12] ✅ [Simulate, Render, Measure: A Video Generation Agent That Measures Its Own Physics](https://arxiv.org/abs/2612.03471) · [Project](https://lixin.ai/PhysVideo) · [Code](https://github.com/LiXin97/PhysVideo) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physvideo.json)

Protocols: [PhysSpec](docs/benchmarks.md#benchmark-physvideo--benchmark-physspec)

<a id="paper-driveblox"></a>

[2026-12] ✅ [DriveBlox: Driving Video Generation from Code-Defined Blocks World with Instance-Level Memory](https://arxiv.org/abs/2612.04169) · [Project](https://minseop-kwak.github.io/DriveBlox/) · [Project](https://github.com/minseop-kwak/DriveBlox) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/driveblox.json)

<a id="paper-cs-wm"></a>

[2026-12] ✅ [CS:WM: A Coactive Code World Model for Multi-Agent Environments](https://arxiv.org/abs/2612.08155) · [Project](https://sc2musa.github.io/CS2_World_Model/) · [Data](https://github.com/sc2musa/esports-worldmodel-datasets) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cs-wm.json)

<a id="paper-agentic-building-sysid"></a>

[2026-12] ✅ [Agentic System Identification for Buildings: Two Approaches](https://arxiv.org/abs/2612.04629) · [Code](https://github.com/EladMichael/agentic_sysid_prompts) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/agentic-building-sysid.json)

<a id="paper-worldlifter"></a>

[2026-12] ❌ [WorldLifter: Photorealistic, Controllable, and Physics-Grounded Scene Generation from a Single Image](https://arxiv.org/abs/2612.00969) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldlifter.json)

<a id="paper-robosimready"></a>

[2026-12] ✅ [RoboSimReady: Can Coding Agents Construct Simulation from Real Observation for Robot Interaction?](https://arxiv.org/abs/2612.00957) · [Project](https://robosimready.github.io) · [Code](https://github.com/RoboSimReady/code) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robosimready.json)

Protocols: [RoboSimReady](docs/benchmarks.md#benchmark-robosimready--benchmark-robosimready)

<a id="paper-reenact"></a>

[2026-12] ✅ [Re-enact, Don't Reconstruct: Compiling Human Videos into Physically Grounded Humanoid Data](https://arxiv.org/abs/2612.01632) · [Project](https://bigdraw.github.io/ReEnact/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/reenact.json)

<a id="paper-proxycam"></a>

[2026-12] ✅ [ProxyCam: Extreme-View Video Reshooting with Proxy Representation](https://arxiv.org/abs/2612.00794) · [Project](https://seonggwanko.github.io/projects/proxycam) · [Project](https://github.com/SeonggwanKo/ProxyCam) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/proxycam.json)

<a id="paper-previsworld"></a>

[2026-12] ✅ [PrevisWorld: Benchmarking Agentic Video Creation through Multi-Level 3D Previsualization](https://arxiv.org/abs/2612.02018) · [Project](https://previsworld.github.io/) · [Code](https://github.com/PrevisWorld/PrevisWorld) · [Data](https://modelscope.cn/datasets/PrevisWorld/PrevisWorld) · [Data](https://github.com/PrevisWorld/PrevisWorld/tree/main/data) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/previsworld.json)

<a id="dataset-previsworld--dataset-previsworld-evaluation-definitions-and-rubrics"></a>

- Dataset: PrevisWorld evaluation definitions and rubrics — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/previsworld.json)

Protocols: [PrevisWorld](docs/benchmarks.md#benchmark-previsworld--benchmark-previsworld)

<a id="paper-orcas"></a>

[2026-12] ❌ [ORCAs: Orchestrated Coding Agents for Scalable Demonstration Generation via Planning Program Synthesis](https://arxiv.org/abs/2612.00846) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/orcas.json)

<a id="paper-generative-renderers-survey"></a>

[2026-12] ✅ [Video Models as Generative Renderers: Foundations, Interfaces, Systems, and Beyond](https://arxiv.org/abs/2612.02428) · [Project](https://genrender-hub.github.io/) · [Project](https://github.com/GenRender-Hub/Awesome-Generative-Renderers) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/generative-renderers-survey.json)

<a id="paper-fastcwm"></a>

[2026-12] ✅ [FastCWM: Streaming Code World Models That Learn from Their Own Renders](https://arxiv.org/abs/2612.01144) · [Project](https://alexander-wu.github.io/FastCWM/) · [Project](https://github.com/Alexander-wu/FastCWM) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/fastcwm.json)

<a id="paper-dominoplanner"></a>

[2026-12] ✅ [DominoPlanner: Making Physical Dynamics Programmable in Video Generation](https://arxiv.org/abs/2612.02403) · [Project](https://infaaa.github.io/DominoPlanner) · [Project](https://github.com/inFaaa/DominoPlanner) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/dominoplanner.json)

<a id="paper-cwm-survey"></a>

[2026-12] ❌ [Code World Models: Architectures, Capabilities, and Evaluation](https://arxiv.org/abs/2612.01249) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cwm-survey.json)

<a id="paper-argo"></a>

[2026-12] ✅ [ARGO: Agentic Reconstruction of Physics-Grounded Growing Orchards from Videos](https://arxiv.org/abs/2612.01946) · [Project](https://perrydoremi.github.io/ARGO/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/argo.json)

<a id="paper-3agamefactory-gamebench"></a>

[2026-12] ✅ [3AGameFactory-GameBench: A Benchmark for Evaluating LLMs' Real-World Game Development Capabilities](https://arxiv.org/abs/2612.01413) · [Code](https://github.com/OpenDCAI/GameFactory-3A) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3agamefactory-gamebench.json)

Protocols: [3AGameFactory-GameBench](docs/benchmarks.md#benchmark-3agamefactory-gamebench--benchmark-3agamefactory-gamebench)

<a id="paper-tellusloom"></a>

[2026-11] ❌ [TellusLoom: Weaving Knowledge into Synthetic Worlds for Dense Prediction in Remote Sensing](https://arxiv.org/abs/2611.40887) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/tellusloom.json)

<a id="paper-simscale"></a>

[2026-11] ✅ [SimScale: Agentic Simulation Data Scaling for Sim-to-Real Policy Learning](https://arxiv.org/abs/2611.41502) · [Project](https://simscale-agentic.github.io/) · [Code](https://github.com/ARISE-Initiative/simscale) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/simscale.json)

<a id="paper-scenewright"></a>

[2026-11] ❌ [SceneWright: Benchmarking Coding Agents on Multi-View Procedural 3D Modeling of Outdoor Scenes](https://arxiv.org/abs/2611.40692) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/scenewright.json)

Protocols: [SceneWright](docs/benchmarks.md#benchmark-scenewright--benchmark-scenewright)

<a id="paper-ref-renderer"></a>

[2026-11] ✅ [Ref-Renderer: Beyond Geometric Proxies for Appearance-Aware Video Worlds](https://arxiv.org/abs/2611.41277) · [Project](https://aawangas.github.io/ref-renderer/) · [Project](https://github.com/Aawangas/ref-renderer) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/ref-renderer.json)

<a id="paper-navcwm"></a>

[2026-11] ✅ [Navigation Code World Model: Decoupling Semantic Path Planning from Visual Rendering](https://arxiv.org/abs/2611.41729) · [Project](https://chenhongjin811.github.io/NavCWM/) · [Project](https://github.com/chenhongjin811/NavCWM-Code) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/navcwm.json)

<a id="paper-ecovid"></a>

[2026-11] ✅ [EcoVid: Efficient Code to Video with a Token-Saving and Geometry-Aware Agent Harness](https://arxiv.org/abs/2611.40472) · [Code](https://github.com/yuriYanZeXuan/EcoVid) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/ecovid.json)

<a id="paper-codingdino"></a>

[2026-11] ✅ [CodingDINO: Learning to Represent What We See as Code with Agentic Reinforcement Learning](https://arxiv.org/abs/2611.40817) · [Project](https://skywalker-yqz.github.io/CodingDINO/) · [Code](https://github.com/Skywalker-yqz/CodingDINO) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/codingdino.json)

<a id="paper-code2rsi"></a>

[2026-11] ✅ [Code2RSI: Towards Recursive Self-Improvement for Real-to-Sim Code World Models](https://arxiv.org/abs/2611.40749) · [Project](https://aigeeksgroup.github.io/Code2RSI) · [Code](https://github.com/AIGeeksGroup/Code2RSI) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code2rsi.json)

<a id="paper-claybench"></a>

[2026-11] ✅ [ClayBench: Evaluating Text-to-Clay-to-Video Generation](https://arxiv.org/abs/2611.40848) · [Project](https://mrakas.github.io/claybench) · [Project](https://github.com/Mrakas/claybench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/claybench.json)

Protocols: [ClayBench](docs/benchmarks.md#benchmark-claybench--benchmark-claybench)

<a id="paper-avcodeedit"></a>

[2026-11] ✅ [AVCodeEdit: Benchmarking Coding Agents on Audio-Video Editing](https://arxiv.org/abs/2611.41298) · [Project](https://avcodeedit.github.io) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/avcodeedit.json)

Protocols: [AVCodeEdit](docs/benchmarks.md#benchmark-avcodeedit--benchmark-avcodeedit)

<a id="paper-scribe3d"></a>

[2026-11] ✅ [Scribe3D: Turning VR Sketch Coordinates into Registered and Editable 3D Part Programs without Training or 2D Detours](https://arxiv.org/abs/2611.39576) · [Project](https://yuyichen.net/scribe3d/) · [Project](https://github.com/andyyuyc/scribe3d) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/scribe3d.json)

<a id="paper-frontiervideo"></a>

[2026-11] ✅ [FrontierVideo: Benchmarking Coding Agents for Professional Video Production](https://arxiv.org/abs/2611.39988) · [Project](https://frontiervideo.github.io/) · [Code](https://github.com/FrontierVideo/FrontierVideo) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/frontiervideo.json)

Protocols: [FrontierVideo](docs/benchmarks.md#benchmark-frontiervideo--benchmark-frontiervideo)

<a id="paper-cinecoder"></a>

[2026-11] ❌ [CineCoder: Training Visual Coding Agents via Agentic RL for Consistent Multi-Shot Video Generation](https://arxiv.org/abs/2611.39699) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cinecoder.json)

<a id="paper-worldsmith"></a>

[2026-11] ✅ [WorldSmith: Unified Agentic 3D and 4D Content Creation](https://arxiv.org/abs/2611.38609) · [Project](https://gkgo14.github.io/worldsmith/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldsmith.json)

<a id="paper-workflow-cad"></a>

[2026-11] ✅ [Mining and Simulating Engineer Workflows for Agentic CAD Modeling](https://arxiv.org/abs/2611.38444) · [Code](https://github.com/workflowcad/Workflow-CAD) · [Project](https://workflowcad.github.io/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/workflow-cad.json)

Protocols: [Workflow-CAD-Bench](docs/benchmarks.md#benchmark-workflow-cad--benchmark-workflow-cad-bench)

<a id="paper-codeartist"></a>

[2026-11] ✅ [Can Code Carry Artistic Style? Executable Programs as Transferable Art](https://arxiv.org/abs/2611.38908) · [Project](https://github.com/sirujiang/CodeArtist) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/codeartist.json)

<a id="paper-aaaworld"></a>

[2026-11] ✅ [AAAWorld: How Far Are We From Generating AAA Games With a Single Prompt?](https://arxiv.org/abs/2611.38800) · [Project](https://bench.cardinal-agi.com/aaaworld) · [Code](https://github.com/InfRec-Cardinal/AAAWorld) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/aaaworld.json)

Protocols: [AAAWorld](docs/benchmarks.md#benchmark-aaaworld--benchmark-aaaworld)

<a id="paper-videorsi"></a>

[2026-11] ✅ [VideoRSI: Verifiable Self-Improvement for Code-to-Video Generation](https://arxiv.org/abs/2611.38151) · [Project](https://steller-chen.github.io/VideoRSI/) · [Code](https://github.com/Steller-Chen/VideoRSI-code) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/videorsi.json)

<a id="paper-robohome"></a>

[2026-11] ✅ [RoboHome: Whole-Home Simulation Scene and Data Generation for Embodied Long-Horizon Loco-Manipulation](https://arxiv.org/abs/2611.37700) · [Code](https://github.com/Roboparty/RoboHome) · [Project](https://roboparty.github.io/RoboHome/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robohome.json)

<a id="paper-predictive-code-worlds"></a>

[2026-11] ❌ [Predictive Code Worlds: Write the World First, Then Predict It, for Robot Code Agents](https://arxiv.org/abs/2611.36808) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/predictive-code-worlds.json)

<a id="paper-mundo"></a>

[2026-11] ✅ [Mundo: Towards Customizable World Models](https://arxiv.org/abs/2611.37932) · [Project](https://mundo-world-model.github.io/) · [Code](https://github.com/Luo-Yihang/Mundo) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/mundo.json)

<a id="paper-memorenderer"></a>

[2026-11] ✅ [MemoRenderer: Code-Driven Generative World Rendering with Geometry-Aligned Memory](https://arxiv.org/abs/2611.37359) · [Project](https://dantargaryen.github.io/memorenderer-project-page/) · [Project](https://github.com/DanTargaryen/MemoRenderer) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/memorenderer.json)

Protocols: [CodeMemBench](docs/benchmarks.md#benchmark-memorenderer--benchmark-codemembench)

<a id="paper-fane"></a>

[2026-11] ❌ [FANE: Function-Aligned Neural Engine for Rule-Consistent Video Game Simulation](https://arxiv.org/abs/2611.37049) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/fane.json)

<a id="paper-codingvbench"></a>

[2026-11] ✅ [CodingVBench: Rethinking Video Quality Evaluation Beyond Generative Models](https://arxiv.org/abs/2611.36927) · [Project](https://openraiser.github.io/CodingVBench) · [Project](https://github.com/OpenRaiser/CodingVBench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/codingvbench.json)

Protocols: [CodingVBench](docs/benchmarks.md#benchmark-codingvbench--benchmark-codingvbench)

<a id="paper-videocos"></a>

[2026-11] ✅ [VideoCoS: When Do Executable World States Help Video Reasoning and Generation?](https://arxiv.org/abs/2611.35375) · [Project](https://videocos.github.io/) · [Code](https://github.com/Yui010206/VideoCoS-code) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/videocos.json)

<a id="paper-reworldbench"></a>

[2026-11] ✅ [ReWorldBench: Evaluating Code-Based Reconstruction and Editing of Realistic 3D Scenes](https://arxiv.org/abs/2611.36206) · [Project](https://wwxs123w.github.io/reworldbench/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/reworldbench.json)

Protocols: [ReWorldBench](docs/benchmarks.md#benchmark-reworldbench--benchmark-reworldbench)

<a id="paper-reelcodebench"></a>

[2026-11] ✅ [ReelCodeBench: Can Frontier LLMs Edit What They Rebuild?](https://arxiv.org/abs/2611.36565) · [Project](https://mrakas.github.io/reelcode) · [Code](https://github.com/Mrakas/reelcode) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/reelcodebench.json)

Protocols: [ReelCodeBench](docs/benchmarks.md#benchmark-reelcodebench--benchmark-reelcodebench)

<a id="paper-playsmith"></a>

[2026-11] ❌ [From Watching to Playing: Auto-Playing Video Games with a Self-Constructed Code World Model](https://arxiv.org/abs/2611.35702) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/playsmith.json)

<a id="paper-playcompass"></a>

[2026-11] ✅ [PlayCompass: Recursive Self-Improvement for Game Generation with Visually Grounded Evolving Rubrics](https://arxiv.org/abs/2611.36378) · [Project](https://fuxiangzhai.github.io/PlayCompass/) · [Code](https://github.com/fuxiangzhai/PlayCompass) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/playcompass.json)

<a id="paper-meshaxiom"></a>

[2026-11] ✅ [MeshAxiom: An Agent-Native 3D Foundation Stack for Programmable Worlds](https://arxiv.org/abs/2611.36484) · [Project](https://alaya-lab.github.io/MeshAxiom/) · [Code](https://github.com/AlayaLab/MeshAxiom) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/meshaxiom.json)

<a id="paper-maliang"></a>

[2026-11] ✅ [MaLiang: Painting Playable Game Worlds from Numbers](https://arxiv.org/abs/2611.35782) · [Project](https://yeyinglab.github.io/MaLiang/) · [Code](https://github.com/YeyingLab/MaLiang) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/maliang.json)

<a id="paper-gameatlas"></a>

[2026-11] ✅ [GameAtlas: Bringing LLM Agents Back to Basics in Visual Coding and Spatial Reasoning for Game Development](https://arxiv.org/abs/2611.36351) · [Project](https://allspark-research.github.io/GameAtlas/) · [Code](https://github.com/AllSpark-Research/GameAtlas) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gameatlas.json)

Protocols: [GameAtlas](docs/benchmarks.md#benchmark-gameatlas--benchmark-gameatlas)

<a id="paper-enrealworld"></a>

[2026-11] ✅ [EnRealWorld: 4D World Creation as Agentic Engineering](https://arxiv.org/abs/2611.36327) · [Project](https://zihanguo1024.github.io/EnRealWorld/) · [Code](https://github.com/ZihanGuo1024/EnRealWorld) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/enrealworld.json)

<a id="paper-blenderfacebench"></a>

[2026-11] ✅ [BlenderFaceBench: Evaluating Multimodal Coding Agents on Interactive Fine-Grained 3D Head Reconstruction](https://arxiv.org/abs/2611.36353) · [Code](https://github.com/BlenderFaceBench/BlenderFaceBench-Open) · [Project](https://blenderfacebench.github.io/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/blenderfacebench.json)

Protocols: [BlenderFaceBench](docs/benchmarks.md#benchmark-blenderfacebench--benchmark-blenderfacebench)

<a id="paper-vibevideoagent"></a>

[2026-11] ✅ [VibeVideoAgent: Closing the Perceptual Loop for Code-Driven Video Generation](https://arxiv.org/abs/2611.34237) · [Code](https://github.com/Kling-Keye/VibeVideoAgent) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/vibevideoagent.json)

<a id="paper-solve-vision-with-code"></a>

[2026-11] ❌ [Solve Vision with Code: Coding Agents Are Stronger Visual Reasoners Than Video Models](https://arxiv.org/abs/2611.34813) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/solve-vision-with-code.json)

<a id="paper-real2simlab"></a>

[2026-11] ✅ [Real2SimLab: A Unified Platform for Real-to-Simulation Transfer](https://arxiv.org/abs/2611.34849) · [Project](https://real2simhub.github.io/) · [Code](https://github.com/Real2SimHub/Real2SimLab) · [Data](https://github.com/Real2SimHub/Awesome-Real2Sim) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/real2simlab.json)

<a id="paper-read-the-world-model"></a>

[2026-11] ❌ [Do We Still Need Reinforcement Learning When We Can Read the World Model?](https://arxiv.org/abs/2611.34656) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/read-the-world-model.json)

<a id="paper-proxygenbench"></a>

[2026-11] ✅ [ProxyGenBench: Benchmarking Proxy-Guided Video Generation](https://arxiv.org/abs/2611.34457) · [Project](https://2kxx.github.io/ProxyGenBench/) · [Code](https://github.com/2kxx/ProxyGenBench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/proxygenbench.json)

Protocols: [ProxyGenBench](docs/benchmarks.md#benchmark-proxygenbench--benchmark-proxygenbench)

<a id="paper-neural-rendering-compiler"></a>

[2026-11] ✅ [Neural Rendering Compiler: Generative Video Models as Programmable Renderers](https://arxiv.org/abs/2611.34680) · [Project](https://openraiser.github.io/NeurCo) · [Project](https://github.com/OpenRaiser/NeurCo) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/neural-rendering-compiler.json)

Protocols: [VComBench](docs/benchmarks.md#benchmark-neural-rendering-compiler--benchmark-vcombench)

<a id="paper-lab2sim"></a>

[2026-11] ❌ [Lab2Sim: Agentic Generation of Interactive Laboratory Equipment from Operation Videos](https://arxiv.org/abs/2611.33705) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/lab2sim.json)

<a id="paper-demofoundry"></a>

[2026-11] ✅ [DemoFoundry: Toward Scalable Photorealistic Robot Data with Coding Agents and Generative Rendering](https://arxiv.org/abs/2611.34671) · [Project](https://robbinw.github.io/DemoFoundry-Web) · [Code](https://github.com/RobbinW/DemoFoundry) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/demofoundry.json)

<a id="paper-simpwm"></a>

[2026-11] ✅ [Simulator-as-Proxy World Model for Robot Manipulation](https://arxiv.org/abs/2611.32786) · [Project](https://tingtingliao.github.io/SimPWM) · [Code](https://github.com/TingtingLiao/SimPWM) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/simpwm.json)

<a id="paper-reset"></a>

[2026-11] ✅ [RESET: One Demonstration, One Verified World, Self-Improved Skills Across Embodiments](https://arxiv.org/abs/2611.31894) · [Project](https://zainzh.github.io/RESET/) · [Project](https://zainzh.github.io/reset-project-page/) · [Code](https://github.com/ZainZh/RESET) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/reset.json)

<a id="paper-playrender"></a>

[2026-11] ❌ [PlayRender: Streaming Neural Rendering for Interactive Worlds](https://arxiv.org/abs/2611.38025) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/playrender.json)

<a id="paper-physmend"></a>

[2026-11] ❌ [PhysMend: Verification-Guided Program Refinement for Physics-Aware Video Generation](https://arxiv.org/abs/2611.32821) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physmend.json)

<a id="paper-mesh-to-remember"></a>

[2026-11] ✅ [A Mesh to Remember: Persistent Appearance for Interactive Video Worlds](https://arxiv.org/abs/2611.32445) · [Project](https://research.nvidia.com/labs/sil/projects/m2r/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/mesh-to-remember.json)

<a id="paper-magpie"></a>

[2026-11] ❌ [MAGPIE: Agentic Multi-Reference Image Generation via Executable Scene Construction](https://arxiv.org/abs/2611.32462) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/magpie.json)

<a id="paper-embodiedstudio"></a>

[2026-11] ✅ [EmbodiedStudio: A Task-Driven Simulation Generation Platform for Embodied Learning and Evaluation](https://arxiv.org/abs/2611.32534) · [Project](https://embodiedstudio.github.io/) · [Code](https://github.com/Runder-sun/EmbodiedStudio) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/embodiedstudio.json)

<a id="paper-codewam"></a>

[2026-11] ✅ [CodeWAM: A Code World Action Model for End-to-End Autonomous Driving](https://arxiv.org/abs/2611.32483) · [Project](https://github.com/Zhisheng-researcher/CodeWAM) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/codewam.json)

<a id="paper-codehoi"></a>

[2026-11] ✅ [CodeHOI: Code with Agents for Physically Plausible 4D Hand-Object Interaction](https://arxiv.org/abs/2611.31976) · [Project](https://shpark97.github.io/CodeHOI/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/codehoi.json)

Protocols: [CodeHOI-Bench](docs/benchmarks.md#benchmark-codehoi--benchmark-codehoi-bench)

<a id="paper-spatial-zero"></a>

[2026-11] ✅ [Spatial-Zero: Self-Evolving Spatial Reasoning in Vision-Language Models from Zero Data](https://arxiv.org/abs/2611.30424) · [Code](https://github.com/YutongLi2024/Spatial-Zero) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/spatial-zero.json)

<a id="paper-robouniverse-10k"></a>

[2026-11] ✅ [RoboUniverse-10K: Toward the Scaling Era of Agentic Robotics via Real-to-Sim Environments](https://arxiv.org/abs/2611.31002) · [Project](https://lab.einsia.ai/robo-universe/) · [Code](https://github.com/Einsia/RoboUniverse-10K) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robouniverse-10k.json)

Protocols: [RoboUniverse-Verified](docs/benchmarks.md#benchmark-robouniverse-10k--benchmark-robouniverse-verified)

<a id="paper-real2worlds2real"></a>

[2026-11] ✅ [Real2Worlds2Real: Scaling Self-Improving Agentic Real2Sim2Real for Robot Manipulation](https://arxiv.org/abs/2611.31098) · [Project](https://real2worlds2real.github.io/) · [Code](https://github.com/real2worlds2real/real2worlds2real) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/real2worlds2real.json)

<a id="paper-cineact"></a>

[2026-11] ❌ [CineAct: Interaction-State Agents for Playable, Branching Film Generation](https://arxiv.org/abs/2611.30613) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cineact.json)

<a id="paper-gameanything"></a>

[2026-11] ✅ [GameAnything: From Any Inspirations to Playable Game Worlds](https://arxiv.org/abs/2611.29238) · [Code](https://github.com/AetherLabsAI/GameAnything) · [Data](https://github.com/AetherLabsAI/GameAnything-Bench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gameanything.json)

Protocols: [GameAnything-Bench](docs/benchmarks.md#benchmark-gameanything--benchmark-gameanything-bench)

<a id="paper-eidetic-cwm"></a>

[2026-11] ✅ [Eidetic Code World Model](https://arxiv.org/abs/2611.28878) · [Project](https://gabrielinger.github.io/Eidetic-Code-World-Model/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/eidetic-cwm.json)

Protocols: [Expedition-33](docs/benchmarks.md#benchmark-eidetic-cwm--benchmark-expedition-33)

<a id="paper-zing-1"></a>

[2026-11] ✅ [Zing-1.0: A Playable World System Built on Controllable Rendering](https://arxiv.org/abs/2611.27336) · [Project](https://zing.loopit.me/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/zing-1.json)

<a id="paper-sceneruler"></a>

[2026-11] ❌ [SceneRuler: Measuring Physical Quantities in Video via Minimal Sufficient Reconstruction](https://arxiv.org/abs/2611.26994) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/sceneruler.json)

<a id="paper-genai4simpy"></a>

[2026-11] ✅ [From Manufacturing Event Logs to Simulation: Enabling SMEs with Agentic AI for SimPy Simulation Generation](https://arxiv.org/abs/2611.27483) · [Code](https://github.com/RaikoPipe/genai4simpy) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/genai4simpy.json)

<a id="paper-world-audit"></a>

[2026-11] ❌ [Efficient Multimodal Agents for Auditing 3D Worlds](https://arxiv.org/abs/2611.25543) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/world-audit.json)

Protocols: [WorldAuditBench](docs/benchmarks.md#benchmark-world-audit--benchmark-worldauditbench)

<a id="paper-sceneanything"></a>

[2026-11] ❌ [SceneAnything: Agentic Reconstruction of Large-Scale Mesh Scenes from a Single Video](https://arxiv.org/abs/2611.25340) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/sceneanything.json)

<a id="paper-prio"></a>

[2026-11] ❌ [PRIO: Pre-trained Representation for Interactive Objects in 4D Worlds](https://arxiv.org/abs/2611.25500) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/prio.json)

<a id="paper-playcraft"></a>

[2026-11] ✅ [PlayCraft: Designing Engaging Games from Agent Play Experience](https://arxiv.org/abs/2611.26624) · [Project](https://playcraft.cheng.website) · [Code](https://github.com/xt4d/PlayCraft) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/playcraft.json)

<a id="paper-oceancoder"></a>

[2026-11] ❌ [OceanCoder: A Verification-Guided Large Language Model for Automated Simulation Modelling in Ocean Engineering](https://arxiv.org/abs/2611.26333) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/oceancoder.json)

<a id="paper-morphtwin"></a>

[2026-11] ❌ [MorphTwin: Enriching Deformable Material Responses from Videos for Morphable and Interactive Physical Twins](https://arxiv.org/abs/2611.25963) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/morphtwin.json)

<a id="paper-hvac-validation"></a>

[2026-11] ❌ [A four-level executable validation protocol for evaluating LLM-generated topology specifications of physics-based HVAC digital twins](https://arxiv.org/abs/2611.25471) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/hvac-validation.json)

<a id="paper-context-renderer"></a>

[2026-11] ✅ [ContextRenderer: Dynamic-Context Video Generation for Interactive Game Worlds](https://arxiv.org/abs/2611.25838) · [Project](https://rainzor.github.io/contextrenderer/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/context-renderer.json)

<a id="paper-coda-davinci"></a>

[2026-11] ✅ [Coda-DaVinci: Reimagining Video Generation with Code2Video](https://arxiv.org/abs/2611.26595) · [Project](https://github.com/FrankYang-17/Coda) · [Code](https://github.com/FrankYang-17/Coda/tree/main/Coda-DaVinci) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/coda-davinci.json)

<a id="paper-chatatom"></a>

[2026-11] ✅ [ChatAtom: A Multi-Agent LLM System for Molecular Dynamics Simulation and Visualization](https://arxiv.org/abs/2611.26782) · [Code](https://github.com/mirage-scidac/chatatom) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/chatatom.json)

<a id="paper-worldruler"></a>

[2026-11] ✅ [WorldRuler: Interactive World Modeling under Configurable Rules](https://arxiv.org/abs/2611.24869) · [Project](https://alaya-lab.github.io/WorldRuler/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldruler.json)

<a id="dataset-worldruler--dataset-ruleverse"></a>

- Dataset: RuleVerse — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldruler.json)

<a id="paper-vol-agent"></a>

[2026-11] ❌ [VOL-Agent: Programming Your Film via Video Orchestration Language Agentic System](https://arxiv.org/abs/2611.23950) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/vol-agent.json)

<a id="paper-simaudit"></a>

[2026-11] ❌ [Phantom Success, Silent Failure: Auditing the Success Checkers of Simulated Manipulation Benchmarks](https://arxiv.org/abs/2611.25179) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/simaudit.json)

<a id="paper-robobuilder"></a>

[2026-11] ✅ [RoboBuilder: Agentic Robot Co-Design with Real-world Video Feedback in the Loop](https://arxiv.org/abs/2611.23855) · [Project](https://ghadinehme.com/robobuilder.github.io/) · [Code](https://github.com/ghadinehme/RoboBuilder) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robobuilder.json)

Protocols: [RoboBuilder](docs/benchmarks.md#benchmark-robobuilder--benchmark-robobuilder)

<a id="paper-movie2game-bench"></a>

[2026-11] ❌ [Movie2Game-Bench: Holistic Evaluation of Film-to-Game Adaptation Beyond Playability](https://arxiv.org/abs/2611.24669) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/movie2game-bench.json)

Protocols: [Movie2Game-Bench](docs/benchmarks.md#benchmark-movie2game-bench--benchmark-movie2game-bench)

<a id="paper-gta-scene"></a>

[2026-11] ✅ [GTA: Generative Tower of Agents for Scalable Holonic Scene Generation](https://arxiv.org/abs/2611.23727) · [Project](https://zt-zeng-tao.github.io/GTA/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gta-scene.json)

<a id="paper-game2player"></a>

[2026-11] ✅ [Game2Player: Scaling Gameplay Experience for Visual Agents through Environment-Player Co-Development](https://arxiv.org/abs/2611.24154) · [Project](https://game2player.github.io/) · [Code](https://github.com/game2player/Game2Player) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/game2player.json)

Protocols: [PlayerBench](docs/benchmarks.md#benchmark-game2player--benchmark-playerbench)

<a id="paper-3d-gamedev-arena"></a>

[2026-11] ❌ [3D GameDev Arena: Benchmarking Coding Agents That Plan, Build, and Playtest extreme Long-Horizon Browser Games](https://arxiv.org/abs/2611.24073) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3d-gamedev-arena.json)

Protocols: [3D GameDev Arena](docs/benchmarks.md#benchmark-3d-gamedev-arena--benchmark-3d-gamedev-arena)

<a id="paper-validated-multiphysics"></a>

[2026-11] ❌ [Reliability by Architecture: Agentic Workflows for Validated Multi-Physics Simulation from Natural Language](https://arxiv.org/abs/2611.23473) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/validated-multiphysics.json)

<a id="paper-rfw-s"></a>

[2026-11] ✅ [RFW-S: Everyday Deformable Objects with Independent Simulation Verification](https://arxiv.org/abs/2611.23056) · [Project](https://sjijs.github.io/RFW-S_website/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/rfw-s.json)

<a id="dataset-rfw-s--dataset-rfw-s"></a>

- Dataset: RFW-S — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/rfw-s.json)

<a id="paper-mave"></a>

[2026-11] ✅ [MAVE: Reconstructing Editable 3D Blockouts from Film Shots](https://arxiv.org/abs/2611.22464) · [Project](https://github.com/yfChang-cv/MAVE) · [Project](https://yfchang-cv.github.io/MAVE/) · [Code](https://github.com/yfChang-cv/MAVE/tree/main/code/eval) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/mave.json)

Protocols: [MAVEBench](docs/benchmarks.md#benchmark-mave--benchmark-mavebench)

<a id="paper-jev-rsi"></a>

[2026-11] ✅ [Think Once, Act Fast: Cost-Effective Recursive Self-Improvement for Decision Model Harness](https://arxiv.org/abs/2611.22432) · [Code](https://github.com/usail-hkust/JevRSI) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/jev-rsi.json)

<a id="paper-crossenv"></a>

[2026-11] ❌ [CrossEnv: Synthesizing Verifiable Cross-Environment Tasks for Long-Horizon Agent Training](https://arxiv.org/abs/2611.22777) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/crossenv.json)

<a id="paper-codereel"></a>

[2026-11] ❌ [CodeReel: Accelerating Code-to-Video Agents with Exact Frame Reuse and Blocking-Aware Scheduling](https://arxiv.org/abs/2611.22967) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/codereel.json)

Protocols: [EditLoop](docs/benchmarks.md#benchmark-codereel--benchmark-editloop)

<a id="paper-code-world-model-2"></a>

[2026-11] ✅ [Code World Model 2.0: Towards Infinite Controllable Video Generation](https://arxiv.org/abs/2611.22925) · [Project](https://www.inclusion-ai.org/CodeWorldModel/) · [Code](https://github.com/inclusionAI/CodeWorldModel) · [Weights](https://huggingface.co/inclusionAI/invoker-render-1.0) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code-world-model-2.json)

<a id="paper-solver2system"></a>

[2026-11] ✅ [Solver to System: LLM Reasoning Across Representations and Execution in Scientific Simulation](https://arxiv.org/abs/2611.21964) · [Code](https://github.com/RohanS14/solver2system) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/solver2system.json)

Protocols: [Solver2System](docs/benchmarks.md#benchmark-solver2system--benchmark-solver2system)

<a id="paper-granulargpt"></a>

[2026-11] ❌ [GranularGPT: Natural-Language-Driven End-to-End Discrete Element Method Simulations](https://arxiv.org/abs/2611.20551) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/granulargpt.json)

<a id="paper-embedgym"></a>

[2026-11] ✅ [EmbedGym: Letting Coding Agents Develop and Debug Embedded Firmware Without Physical Hardware](https://arxiv.org/abs/2611.21845) · [Project](https://embedgym.github.io/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/embedgym.json)

Protocols: [EmbedGym-Bench](docs/benchmarks.md#benchmark-embedgym--benchmark-embedgym-bench)

<a id="paper-fliptest"></a>

[2026-11] ✅ [The Flip Test: Video World Models Fail to Learn the World State](https://arxiv.org/abs/2611.19822) · [Project](https://romyluo.com/blog/fliptest/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/fliptest.json)

<a id="paper-gamewm"></a>

[2026-11] ❌ [GameWM: Toward Next-Generation Video Games with Interaction-Centric World Models](https://arxiv.org/abs/2611.19247) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gamewm.json)

<a id="paper-telephysica"></a>

[2026-11] ❌ [TelePhysica: Agentic Reconstruction of Physically Interactive Scenes](https://arxiv.org/abs/2611.18078) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/telephysica.json)

<a id="paper-sceneagent"></a>

[2026-11] ✅ [SceneAgent: A Multi-Agent Framework for Portable Game Scene Generation](https://arxiv.org/abs/2611.17821) · [Project](https://xingyi-li.github.io/sceneagent/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/sceneagent.json)

Protocols: [GameSceneBench](docs/benchmarks.md#benchmark-sceneagent--benchmark-gamescenebench)

<a id="paper-octave"></a>

[2026-11] ✅ [OCTAVE: A Capability-Resolved Benchmark for End-to-End HTML5 Game Generation](https://arxiv.org/abs/2611.17681) · [Project](https://rezona-ai.github.io/benchmark-site/) · [Code](https://github.com/rezona-ai/octave-bench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/octave.json)

Protocols: [OCTAVE](docs/benchmarks.md#benchmark-octave--benchmark-octave)

<a id="paper-worlddraft"></a>

[2026-11] ✅ [WorldDraft: If Code Builds the World, Can Video Models Just Render It?](https://arxiv.org/abs/2611.16217) · [Project](https://haroldchen19.github.io/WorldDraft-site/) · [Code](https://github.com/KevinHuge/WorldDraft) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worlddraft.json)

Protocols: [WorldDraft](docs/benchmarks.md#benchmark-worlddraft--benchmark-worlddraft)

<a id="paper-bwm-forge"></a>

[2026-11] ✅ [BWM-Forge: Agentic World Programming for Embodied Intelligence](https://arxiv.org/abs/2611.16221) · [Project](https://bwm-forge.github.io/) · [Code](https://github.com/Lcixs/BWM-Forge) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/bwm-forge.json)

<a id="paper-vibeprevisbench"></a>

[2026-11] ✅ [VibePrevisBench: Evaluating Agentic Coding for 4D Scene Generation in Blender](https://arxiv.org/abs/2611.15789) · [Project](https://vibeprevisbench.github.io/) · [Code](https://github.com/vibeprevisbench/vibeprevisbench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/vibeprevisbench.json)

Protocols: [VibePrevisBench](docs/benchmarks.md#benchmark-vibeprevisbench--benchmark-vibeprevisbench)

<a id="paper-gradient-aware-cfd"></a>

[2026-11] ❌ [Gradient-Aware AI Agents for Autonomous Turbulence Model Discovery via Differentiable CFD](https://arxiv.org/abs/2611.16082) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gradient-aware-cfd.json)

<a id="paper-cocode-world"></a>

[2026-11] ✅ [CoCode-World: Shared 3D Proxy Representation for Multi-Player World Models](https://arxiv.org/abs/2611.15602) · [Project](https://iapple233.github.io/CCW/) · [Data](https://huggingface.co/datasets/iapple1/CoCode-World-Data) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cocode-world.json)

<a id="dataset-cocode-world--dataset-cocode-world-data"></a>

- Dataset: CoCode World Data — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cocode-world.json)

<a id="paper-posg-world-evaluation"></a>

[2026-11] ✅ [Evaluating LLM-Generated World Models for Neuro-Symbolic Reasoning](https://arxiv.org/abs/2611.14419) · [Code](https://github.com/GaganaMD/world-model-suite/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/posg-world-evaluation.json)

Protocols: [POSG world-model evaluation](docs/benchmarks.md#benchmark-posg-world-evaluation--benchmark-posg-world-model-evaluation)

<a id="paper-pneugen"></a>

[2026-11] ❌ [PneuGen: Task-Driven Agentic Co-Design of Soft Pneumatic Robots](https://arxiv.org/abs/2611.13344) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/pneugen.json)

<a id="paper-physopsd"></a>

[2026-11] ✅ [PhysOPSD: Code as Privilege for Physically Plausible Video Generation](https://arxiv.org/abs/2611.12411) · [Project](https://haroldchen19.github.io/PhysOPSD-site/) · [Project](https://github.com/aigc3d/PhysOPSD) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physopsd.json)

<a id="paper-mechfoundry"></a>

[2026-11] ✅ [MechFoundry: An agentic loop that poses and performs engineering analyses and optimization of real-world objects](https://arxiv.org/abs/2611.14571) · [Code](https://github.com/LuoXueling/MechFoundry) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/mechfoundry.json)

<a id="paper-holidayfactory"></a>

[2026-11] ❌ [HolidayFactory 1.0: Simulating, Generating, and Evaluating Industrial Robot Tasks](https://arxiv.org/abs/2611.11789) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/holidayfactory.json)

Protocols: [24/7-BENCH](docs/benchmarks.md#benchmark-holidayfactory--benchmark-24-7-bench)

<a id="paper-gtagym"></a>

[2026-11] ✅ [GTAGym: AAA Game Tasks Environment for Evaluation and Reinforcement Learning](https://arxiv.org/abs/2611.13028) · [Code](https://github.com/ljbro/GTAGym) · [Data](https://huggingface.co/datasets/OpenMOSS-Team/GTAVBench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gtagym.json)

<a id="dataset-gtagym--dataset-gtavbench"></a>

- Dataset: GTAVBench — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gtagym.json)

Protocols: [GTAVBench / GTAVBench-AGI](docs/benchmarks.md#benchmark-gtagym--benchmark-gtavbench-gtavbench-agi)

<a id="paper-aspire"></a>

[2026-11] ❌ [ASPIRE: An Agentic System-Identification Platform for Iterative Reasoning and Exploration](https://arxiv.org/abs/2611.13114) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/aspire.json)

<a id="paper-spatial-harness"></a>

[2026-11] ✅ [Spatial Harness: Grounding Spatial Reasoning in Executable World States with Physics Engines](https://arxiv.org/abs/2611.11344) · [Project](https://github.com/tmlr-group/Spatial-Harness) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/spatial-harness.json)

<a id="paper-softpat3d"></a>

[2026-11] ❌ [SoftPAT3D: Physics-Augmented Text-to-3D Scene Generation with Deformables](https://arxiv.org/abs/2611.11087) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/softpat3d.json)

<a id="paper-script2play"></a>

[2026-11] ❌ [From Game Generation to Game Playing: Fully Automated Ability Training for Vision-Language-Action Models](https://arxiv.org/abs/2611.11136) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/script2play.json)

<a id="paper-simulean"></a>

[2026-11] ✅ [Agentic discrete-event simulation for manufacturing system design: an open 3D simulator, a benchmark and an industrial case](https://arxiv.org/abs/2611.10602) · [Code](https://github.com/simulean/SimuLean) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/simulean.json)

<a id="paper-blenderforge"></a>

[2026-11] ✅ [BlenderFORGE: Framework for Optimizing Reactive 3D-Graphics Editing Ability of MLLMs](https://arxiv.org/abs/2611.10768) · [Project](https://sensetime-fvg.github.io/BlenderFORGE/) · [Project](https://github.com/SenseTime-FVG/BlenderFORGE) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/blenderforge.json)

Protocols: [BlenderFORGE editing suite](docs/benchmarks.md#benchmark-blenderforge--benchmark-blenderforge-editing-suite)

<a id="paper-video-coder"></a>

[2026-11] ✅ [Video-Coder: Reinforcing Agentic Coding for Video Generation](https://arxiv.org/abs/2611.09894) · [Project](https://cywang735.github.io/Video-Coder/) · [Code](https://github.com/CYWang735/Video-Coder) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/video-coder.json)

<a id="paper-frontier3dbench"></a>

[2026-11] ❌ [Frontier3DBench: Benchmarking Coding Agents for 3D Creation across Objects, Scenes, and Interactive Open Worlds](https://arxiv.org/abs/2611.09017) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/frontier3dbench.json)

Protocols: [Frontier3DBench](docs/benchmarks.md#benchmark-frontier3dbench--benchmark-frontier3dbench)

<a id="paper-playgen2"></a>

[2026-11] ✅ [PlayGen2: Learning Real-Time Playable Worlds with Explicit 3D State](https://arxiv.org/abs/2611.07867) · [Code](https://github.com/MajorDavidZhang/PlayGen-2) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/playgen2.json)

<a id="paper-webharbor"></a>

[2026-11] ✅ [WebHarbor: Docking Real Websites for Evolving GUI Agent Environments](https://arxiv.org/abs/2611.03634) · [Code](https://github.com/aiming-lab/WebHarbor) · [Project](https://aiming-lab.github.io/WebHarbor/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/webharbor.json)

<a id="paper-sage-dynamics"></a>

[2026-11] ❌ [Discovering hierarchical governing equations for community-structured complex network dynamics with LLM agents](https://arxiv.org/abs/2611.02816) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/sage-dynamics.json)

<a id="paper-agentic-graphics-survey"></a>

[2026-11] ❌ [Advances in Agentic Computer Graphics](https://arxiv.org/abs/2611.01860) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/agentic-graphics-survey.json)

<a id="paper-worldsketch"></a>

[2026-10] ❌ [WorldSketch: Sketching World Models for Zero-Shot Mobile Manipulation](https://arxiv.org/abs/2611.00513) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldsketch.json)

<a id="paper-wizard"></a>

[2026-10] ❌ [Wizard: Manipulate Any World in Real Time via Agentic Control](https://arxiv.org/abs/2610.40339) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/wizard.json)

Protocols: [WBench](docs/benchmarks.md#benchmark-wizard--benchmark-wbench)

<a id="paper-rfw-a"></a>

[2026-10] ✅ [RFW-A: Agentic Procedural Generation of 400K Articulated Assets over 500 Categories](https://arxiv.org/abs/2610.40333) · [Project](https://brain-labbb.github.io/RFW_A_web/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/rfw-a.json)

<a id="dataset-rfw-a--dataset-rfw-a-400k"></a>

- Dataset: RFW-A-400K — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/rfw-a.json)

<a id="paper-gym-anything"></a>

[2026-10] ✅ [Gym-Anything for Robotics: Scaling physical simulations with digital agents](https://arxiv.org/abs/2610.40565) · [Project](https://gym-anything.github.io/robotics) · [Code](https://github.com/gym-anything/robotics) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gym-anything.json)

Protocols: [RoboWorld](docs/benchmarks.md#benchmark-gym-anything--benchmark-roboworld)

<a id="paper-fight-world-model"></a>

[2026-10] ✅ [Fight World Model: Customizable Combat through Visual Interaction Proxies](https://arxiv.org/abs/2610.40607) · [Project](https://fight-world-model.github.io) · [Project](https://github.com/fight-world-model/FWM) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/fight-world-model.json)

<a id="paper-dycraft"></a>

[2026-10] ✅ [DyCraft: An Agentic System for Long-Horizon 4D Scene Generation](https://arxiv.org/abs/2610.40754) · [Project](https://dy-craft.github.io/) · [Code](https://github.com/jefftan969/dycraft) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/dycraft.json)

<a id="paper-algebraic-world-model"></a>

[2026-10] ✅ [Algebraic World Model: From Exploration to Proofs](https://arxiv.org/abs/2610.40503) · [Project](https://ephemeral6.github.io/awm-site/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/algebraic-world-model.json)

<a id="paper-ruleforge"></a>

[2026-10] ❌ [RuleForge: Inferring and Instantiating Latent Visual Rules as Executable Programs](https://arxiv.org/abs/2610.38737) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/ruleforge.json)

Protocols: [Bongard-Forge100k](docs/benchmarks.md#benchmark-ruleforge--benchmark-bongard-forge100k)

<a id="paper-cineu"></a>

[2026-10] ❌ [Cinematize from Unreal: Agentic Choreography for Controllable World Simulation](https://arxiv.org/abs/2610.38468) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cineu.json)

<a id="paper-3dcodeedit"></a>

[2026-10] ❌ [3DCodeEdit: Benchmarking Instruction-Guided 3D Program Editing](https://arxiv.org/abs/2610.38231) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3dcodeedit.json)

Protocols: [3DCodeEdit](docs/benchmarks.md#benchmark-3dcodeedit--benchmark-3dcodeedit)

<a id="paper-webanything"></a>

[2026-10] ✅ [WebAnything: From the Wild Web to Scalable Agent Environments](https://arxiv.org/abs/2610.37786) · [Code](https://github.com/china-qijizhifeng/Web-Anything) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/webanything.json)

<a id="paper-synthapi"></a>

[2026-10] ❌ [Scaling Laws for Tool-Use Agents via Controllable Environment Synthesis](https://arxiv.org/abs/2610.37648) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/synthapi.json)

<a id="paper-scintbench"></a>

[2026-10] ❌ [ScIntBench: Physical Interaction Plausibility in 3D Scene Generation](https://arxiv.org/abs/2610.37326) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/scintbench.json)

Protocols: [ScIntBench](docs/benchmarks.md#benchmark-scintbench--benchmark-scintbench)

<a id="paper-sceneevolve"></a>

[2026-10] ✅ [Learning to Code the World: Harness Evolution for Compositional 3D Reconstruction](https://arxiv.org/abs/2610.37046) · [Project](https://haoyu-agent.github.io/SceneEvolve) · [Code](https://github.com/haoyu-agent/SceneEvolve_Code) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/sceneevolve.json)

<a id="paper-codecap-bench"></a>

[2026-10] ✅ [CodeCap-Bench: Can Code Serve as a Good Video Caption?](https://arxiv.org/abs/2610.37341) · [Code](https://github.com/FrankYang-17/Coda/tree/main/CodeCap-Bench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/codecap-bench.json)

Protocols: [CodeCap-Bench](docs/benchmarks.md#benchmark-codecap-bench--benchmark-codecap-bench)

<a id="paper-trinity"></a>

[2026-10] ❌ [The Trinity: Capability-Driven Recursive Self-Improvement for Multimodal Agents](https://arxiv.org/abs/2610.36077) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/trinity.json)

<a id="paper-sceneagent-real2sim"></a>

[2026-10] ❌ [SceneAgent: An Agentic Pipeline from 3D and 4D Captures to Simulation Environments](https://arxiv.org/abs/2610.34745) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/sceneagent-real2sim.json)

<a id="paper-physevolve"></a>

[2026-10] ✅ [PhysEvolve: Verifier-grounded Self-evolution for Physical Reasoning with Executable Worlds](https://arxiv.org/abs/2610.34921) · [Project](https://yelonhu.github.io/physevolve-page/) · [Code](https://github.com/yelonhu/PhysEvolve) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physevolve.json)

<a id="paper-boxworld"></a>

[2026-10] ✅ [BoxWorld: Let World Engines Control and Video Generators Render](https://arxiv.org/abs/2610.36371) · [Project](https://boxworld-web.github.io) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/boxworld.json)

Protocols: [PairedStateBench](docs/benchmarks.md#benchmark-boxworld--benchmark-pairedstatebench)

<a id="paper-tempo-zero"></a>

[2026-10] ✅ [Tempo-Zero: Recursive Self-Play in Executable Worlds for Video Reasoning](https://arxiv.org/abs/2610.32433) · [Project](https://alchemist-jo.github.io/tempo-zero/) · [Code](https://github.com/Alchemist-Jo/tempo-zero-code) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/tempo-zero.json)

<a id="paper-scenebloom"></a>

[2026-10] ✅ [SceneBloom: Agentic Indoor Environment Generation with Realistic and Diverse Layouts for Embodied Learning](https://arxiv.org/abs/2610.32978) · [Code](https://github.com/Tinaliu0123/scenebloom) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/scenebloom.json)

<a id="paper-worldmirror"></a>

[2026-10] ✅ [WorldMirror: Agentic Real-to-Sim Generation of Interactive Worlds from In-the-Wild Robot Demonstrations](https://arxiv.org/abs/2610.31834) · [Project](https://worldmirror-page.github.io/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldmirror.json)

<a id="paper-trace2world"></a>

[2026-10] ❌ [Trace2World: Reconstructing App Worlds from Real Interaction Traces for Scalable GUI Agent Training](https://arxiv.org/abs/2610.30792) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/trace2world.json)

<a id="paper-filmflow"></a>

[2026-10] ❌ [FilmFlow: Agentic System for 3D Virtual Film Cinematography](https://arxiv.org/abs/2610.30753) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/filmflow.json)

Protocols: [CinemaBench](docs/benchmarks.md#benchmark-filmflow--benchmark-cinemabench)

<a id="paper-anygamerenderer"></a>

[2026-10] ✅ [AnyGameRenderer: Entity-Consistent Generative Rendering Across Games and an Entity-Level Benchmark](https://arxiv.org/abs/2610.31466) · [Project](https://alaya-lab.github.io/AnyGameRenderer) · [Code](https://github.com/AlayaLab/AnyGameRenderer) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/anygamerenderer.json)

<a id="paper-worldstream"></a>

[2026-10] ✅ [WorldStream: Streaming Interactive 3D Worlds with Hierarchical Planning and Persistent State](https://arxiv.org/abs/2610.28827) · [Project](https://krennic999.github.io/WorldStream/) · [Project](https://github.com/krennic999/WorldStream) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldstream.json)

<a id="paper-solarrenderer"></a>

[2026-10] ✅ [SolarRenderer: Few-Step Generative Reference Rendering](https://arxiv.org/abs/2610.28630) · [Project](https://enderfga.cn/SolarRenderer) · [Code](https://github.com/Enderfga/SolarRenderer) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/solarrenderer.json)

<a id="paper-neoworld-3"></a>

[2026-10] ❌ [NeoWorld-3: From Pixels to Code-Defined Physical Worlds](https://arxiv.org/abs/2610.27690) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/neoworld-3.json)

<a id="paper-matrix-game-4"></a>

[2026-10] ✅ [Matrix-Game 4.0: Harnessing Video Models for Real-Time Playable Game Worlds](https://arxiv.org/abs/2610.27999) · [Project](https://matrix-game-v4-0.github.io/page/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/matrix-game-4.json)

<a id="paper-wildawm"></a>

[2026-10] ✅ [Agent World Model in the Wild: Computer-Use Agent Environment Synthesis](https://arxiv.org/abs/2610.26828) · [Code](https://github.com/MSR-Orchard/WildAWM) · [Project](https://msr-orchard.github.io/WildAWM/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/wildawm.json)

<a id="paper-state-world-models"></a>

[2026-10] ✅ [State World Models: Execute the Rules, Generate the Pixels](https://arxiv.org/abs/2610.26811) · [Code](https://github.com/Zhangyr2022/StateWorldModel) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/state-world-models.json)

Protocols: [WorldState-Bench](docs/benchmarks.md#benchmark-state-world-models--benchmark-worldstate-bench)

<a id="paper-infinidream"></a>

[2026-10] ✅ [InfiniDream: Open-Ended Photorealistic 3D Worlds Through Procedural Generation](https://arxiv.org/abs/2610.26853) · [Project](https://yichuanh.github.io/infinidream-page/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/infinidream.json)

<a id="paper-cegame-bench"></a>

[2026-10] ❌ [From Code to Playable Systems: CEGame-Bench for Long-Horizon Game Creation Agents](https://arxiv.org/abs/2610.26098) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cegame-bench.json)

Protocols: [CEGame-Bench](docs/benchmarks.md#benchmark-cegame-bench--benchmark-cegame-bench)

<a id="paper-modelica-agents"></a>

[2026-10] ❌ [LLM Agents as Suppliers of Physical System Models: Calibration and Acceptance in Modelica](https://arxiv.org/abs/2610.25019) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/modelica-agents.json)

<a id="paper-industrialcad-1400"></a>

[2026-10] ❌ [IndustrialCAD-1400: Benchmarking Detailed Industrial Assemblies from Text](https://arxiv.org/abs/2610.24789) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/industrialcad-1400.json)

Protocols: [IndustrialCAD-1400](docs/benchmarks.md#benchmark-industrialcad-1400--benchmark-industrialcad-1400)

<a id="paper-mallea"></a>

[2026-10] ✅ [Mallea: Building, Steering, and Memorizing Worlds with Coding Agent](https://arxiv.org/abs/2610.21283) · [Project](https://lxycopper.github.io/Mallea) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/mallea.json)

<a id="paper-3dcodeverse"></a>

[2026-10] ✅ [3DCodeVerse: Exploring 3D Worlds as Code](https://arxiv.org/abs/2610.22341) · [Project](https://3dcodeverse.com/) · [Code](https://github.com/gaoypeng/3dcodeverse) · [Data](https://huggingface.co/datasets/3dcodeverse/3dcodeverse-2m) · [Data](https://huggingface.co/datasets/3dcodeverse/3dcodeverse-awesome-showcase) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3dcodeverse.json)

<a id="dataset-3dcodeverse--dataset-3dcodeverse-2m"></a>

- Dataset: 3DCodeVerse-2M — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3dcodeverse.json)

<a id="dataset-3dcodeverse--dataset-3dcodeverse-awesome-showcase"></a>

- Dataset: 3DCodeVerse Awesome Showcase — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3dcodeverse.json)

<a id="paper-wedge"></a>

[2026-10] ✅ [From Failures to Learnable Worlds: Policy-Conditioned Environment Generation for Navigation Agents](https://arxiv.org/abs/2610.19420) · [Project](https://zhangyuejoslin.github.io/WEDGE/) · [Code](https://github.com/zhangyuejoslin/WEDGE) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/wedge.json)

<a id="paper-spectral-world-renderer"></a>

[2026-10] ✅ [Spectral World Renderer: Unified 3D Hyperspectral Unmixing](https://arxiv.org/abs/2610.19520) · [Project](https://ming053l.github.io/Spectral-World-Renderer/) · [Code](https://github.com/ming053l/Spectral-World-Renderer) · [Data](https://huggingface.co/datasets/ming0531/SWR-Bench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/spectral-world-renderer.json)

<a id="dataset-spectral-world-renderer--dataset-swr-bench"></a>

- Dataset: SWR-Bench — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/spectral-world-renderer.json)

<a id="paper-blenderworld"></a>

[2026-10] ✅ [BlenderWorld: Benchmarking Visual Agents for 3D Creation from Real-World References](https://arxiv.org/abs/2610.23986) · [Code](https://github.com/QwenLM/BlenderWorld) · [Project](https://blenderworld.github.io/) · [Data](https://huggingface.co/datasets/Qwen/BlenderWorld) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/blenderworld.json)

<a id="dataset-blenderworld--dataset-blenderworld"></a>

- Dataset: BlenderWorld — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/blenderworld.json)

Protocols: [BlenderWorld](docs/benchmarks.md#benchmark-blenderworld--benchmark-blenderworld)

<a id="paper-rvpa"></a>

[2026-10] ❌ [Write Once, Plan Many: Building Reusable Visual Planning Systems from One Scene](https://arxiv.org/abs/2610.19234) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/rvpa.json)

<a id="paper-robosimstudio"></a>

[2026-10] ✅ [RoboSimStudio: An Interactive Toolkit for Human and Agent Rapid Real2Sim of Robot Manipulation Tasks](https://arxiv.org/abs/2610.18835) · [Project](https://robosimstudio.github.io) · [Code](https://github.com/robosimstudio/robosimstudio) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robosimstudio.json)

<a id="paper-dr-wm"></a>

[2026-10] ❌ [From Pixels to Executable Physics: Behavior-Grounded World Models for Embodied Action Consequence Prediction](https://arxiv.org/abs/2610.17630) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/dr-wm.json)

<a id="paper-code2worlds-2"></a>

[2026-10] ✅ [Code2Worlds-2: Physically Plausible Agent Harness for Embodied World Simulation](https://arxiv.org/abs/2610.17651) · [Code](https://github.com/AIGeeksGroup/Code2Worlds-2) · [Project](https://aigeeksgroup.github.io/Code2Worlds-2) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code2worlds-2.json)

Protocols: [SimCode4D](docs/benchmarks.md#benchmark-code2worlds-2--benchmark-simcode4d)

<a id="paper-physcodegym"></a>

[2026-10] ✅ [PhysCodeGym: Benchmarking Coding Agents for Physically Verifiable 4D Reconstruction](https://arxiv.org/abs/2610.17288) · [Code](https://github.com/ShaoShuai0605/PhysCodeGym) · [Data](https://huggingface.co/datasets/ShaoShuai0605/PhysCodeGym) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physcodegym.json)

<a id="dataset-physcodegym--dataset-physcodegym"></a>

- Dataset: PhysCodeGym — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physcodegym.json)

Protocols: [PhysCodeGym](docs/benchmarks.md#benchmark-physcodegym--benchmark-physcodegym)

<a id="paper-game-creation-agents"></a>

[2026-10] ✅ [Game-Creation-Agents: Autonomous Game Production](https://arxiv.org/abs/2610.16776) · [Code](https://github.com/Tencent/Game-Creation-Agents) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/game-creation-agents.json)

<a id="paper-davinci-tool"></a>

[2026-10] ✅ [Davinci-Tool: Scaling Agentic Tool-Use Supervision with Verifiable Executable Environments](https://arxiv.org/abs/2610.16867) · [Code](https://github.com/MassLab-SII/Davinci-Tool) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/davinci-tool.json)

<a id="dataset-davinci-tool--dataset-davinci-tool-trajectories"></a>

- Dataset: Davinci-Tool trajectories — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/davinci-tool.json)

<a id="paper-d-world"></a>

[2026-10] ❌ [D-World: An Explicit World-Language-Action Model with Recursive Self-Improvement under Dual Control](https://arxiv.org/abs/2610.17114) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/d-world.json)

<a id="paper-physimcode"></a>

[2026-10] ✅ [PhySimCode: A Benchmark and Evaluation Method for Physics Video to Code Generation](https://arxiv.org/abs/2610.15722) · [Code](https://github.com/SourajaKundu/PhySimCode) · [Project](https://sourajakundu.github.io/PhySimCode/) · [Data](https://huggingface.co/datasets/SourajaKundu123/PhySimCode) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physimcode.json)

<a id="dataset-physimcode--dataset-physimcode-generated-corpus"></a>

- Dataset: PhySimCode generated corpus — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physimcode.json)

<a id="dataset-physimcode--dataset-physimcode-public-evaluation-release"></a>

- Dataset: PhySimCode public evaluation release — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physimcode.json)

Protocols: [PhySimCode](docs/benchmarks.md#benchmark-physimcode--benchmark-physimcode)

<a id="paper-ante"></a>

[2026-10] ❌ [ANTE: Anticipate, Then Execute -- Learning Internal World Models for Coding Agents from Verified Beliefs](https://arxiv.org/abs/2610.15368) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/ante.json)

<a id="paper-exeworldbench"></a>

[2026-10] ✅ [ExeWorldBench: Benchmarking Code-Based Executable 3D World Modeling](https://arxiv.org/abs/2610.15166) · [Project](https://helen1p.github.io/ExeWorldBench/) · [Project](https://github.com/Helen1p/ExeWorldBench) · [Data](https://huggingface.co/datasets/HelenPeng/ExeWorldBench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/exeworldbench.json)

Protocols: [ExeWorldBench](docs/benchmarks.md#benchmark-exeworldbench--benchmark-exeworldbench)

<a id="paper-vetr"></a>

[2026-10] ❌ [VETR: Execution-Grounded Self-Improving Agent for Symbolic Graphics Reasoning](https://arxiv.org/abs/2610.13098) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/vetr.json)

<a id="paper-roleworld"></a>

[2026-10] ❌ [RoleWorld: Knowledge Transfer in World Modeling with Functional Role Abstractions](https://arxiv.org/abs/2610.13172) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/roleworld.json)

<a id="paper-usdcraft"></a>

[2026-10] ✅ [USDCraft: Geometrically Grounded Programmatic Modeling of Articulated 3D Assets for Simulation](https://arxiv.org/abs/2610.11322) · [Project](https://nvlabs.github.io/USDCraft/v1/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/usdcraft.json)

<a id="paper-memento-3"></a>

[2026-10] ❌ [Memento 3: Model-Based Recursive Self-Improvement through Reflective Rulebooks](https://arxiv.org/abs/2610.11794) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/memento-3.json)

<a id="paper-llm-idea"></a>

[2026-10] ✅ [LLM-IDEA: Identifiability-Driven Experimental Agent for Autonomous Discovery of Mechanistic World Models](https://arxiv.org/abs/2610.11253) · [Code](https://github.com/Suraskey/llm-idea) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/llm-idea.json)

<a id="paper-agentgarten"></a>

[2026-10] ✅ [AgentGarten: Code Worlds for Evolving Agents](https://arxiv.org/abs/2610.12374) · [Project](https://mirros-lab.github.io/agent-garten) · [Weights](https://huggingface.co/MirroS-Lab/AgentGarten-renderer) · [Code](https://github.com/MirroS-Lab/AgentGarten) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/agentgarten.json)

<a id="paper-worldsolver"></a>

[2026-10] ✅ [WorldSolver: Can LLM Agents Simulate the Physical Dynamics via Solver Generation?](https://arxiv.org/abs/2610.08720) · [Code](https://github.com/sirujiang/WorldSolver) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldsolver.json)

Protocols: [WorldSolver](docs/benchmarks.md#benchmark-worldsolver--benchmark-worldsolver)

<a id="paper-code2games"></a>

[2026-10] ✅ [Code2Games: Enabling Coding Agents for Gaming World Generation](https://arxiv.org/abs/2610.05033) · [Code](https://github.com/AIGeeksGroup/Code2Games) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code2games.json)

Protocols: [GameCode4D](docs/benchmarks.md#benchmark-code2games--benchmark-gamecode4d)

<a id="paper-video2world"></a>

[2026-10] ✅ [Video2World: Benchmarking Coding Agents for Interactive World Modeling from Embodied Videos](https://arxiv.org/abs/2610.04432) · [Project](https://aetherlabsai.github.io/Video2World) · [Code](https://github.com/AetherLabsAI/Video2World) · [Data](https://huggingface.co/datasets/AetherLabs-AI/Video2World) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/video2world.json)

Protocols: [Video2World](docs/benchmarks.md#benchmark-video2world--benchmark-video2world)

<a id="paper-envdreamer"></a>

[2026-10] ❌ [EnvDreamer: Large-Scale Multimodal-to-Environment Generation for Embodied AI](https://arxiv.org/abs/2610.04301) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/envdreamer.json)

<a id="paper-robochemgym"></a>

[2026-10] ❌ [RoboChemGym: A Protocol-Driven Generative Simulation Framework for Long-Horizon Chemical Manipulation](https://arxiv.org/abs/2610.02708) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robochemgym.json)

<a id="paper-ego2world"></a>

[2026-10] ❌ [Ego2World: Compiling Egocentric Cooking Videos into Executable Worlds for Belief-State Planning](https://arxiv.org/abs/2610.02715) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/ego2world.json)

Protocols: [Ego2World](docs/benchmarks.md#benchmark-ego2world--benchmark-ego2world)

<a id="paper-4dcodebench"></a>

[2026-10] ✅ [4DCodeBench: Benchmarking Agents on Inverse Graphics of Dynamic Scenes](https://arxiv.org/abs/2610.03715) · [Code](https://github.com/4DCodeBench/4DCodeBench) · [Project](https://4dcodebench.com/) · [Data](https://huggingface.co/datasets/4DCodeBench/Dataset-Real-World) · [Data](https://huggingface.co/datasets/4DCodeBench/Dataset-Synthetic) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/4dcodebench.json)

Protocols: [4DCodeBench](docs/benchmarks.md#benchmark-4dcodebench--benchmark-4dcodebench)

<a id="paper-prowbench"></a>

[2026-10] ✅ [PROWBench: Do Video Models Render What the Program Specifies?](https://arxiv.org/abs/2610.02205) · [Code](https://github.com/AlayaLab/PROWBench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/prowbench.json)

Protocols: [PROWBench](docs/benchmarks.md#benchmark-prowbench--benchmark-prowbench)

<a id="paper-igmworld"></a>

[2026-10] ✅ [World Editing: Intervening on Executable Worlds at Increasing Depth](https://arxiv.org/abs/2610.02331) · [Code](https://github.com/vinesmsuic/IGMWorld/) · [Project](https://vinesmsuic.github.io/IGMWorld/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/igmworld.json)

Protocols: [IGMBench](docs/benchmarks.md#benchmark-igmworld--benchmark-igmbench)

<a id="paper-rsigame"></a>

[2026-09] ✅ [RSIGame: Autonomous Agentic Game Development with Recursive Self-improvement](https://arxiv.org/abs/2609.39045) · [Project](https://huggingface.co/spaces/RSIGame/rsigame-page) · [Code](https://github.com/WenyiWU0111/RSIGame) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/rsigame.json)

<a id="paper-physis-lang"></a>

[2026-09] ❌ [Physis-Lang: Self-Evolving Language as a Physical Representation for Video World Model](https://arxiv.org/abs/2609.40358) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physis-lang.json)

<a id="paper-kepler"></a>

[2026-09] ✅ [Kepler: Auditable World Models for ARC-AGI-3](https://arxiv.org/abs/2610.00834) · [Code](https://github.com/Cveinnt/kepler) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/kepler.json)

<a id="paper-text2sim"></a>

[2026-09] ❌ [Text2Sim: Agentic Physics-Based Simulation Generation with Distilled Expertise](https://arxiv.org/abs/2609.36593) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/text2sim.json)

<a id="paper-real2gym"></a>

[2026-09] ✅ [Real2Gym: Building Gyms from Videos, Bringing Skills to Robots](https://arxiv.org/abs/2609.37089) · [Project](https://real2gym.github.io/) · [Code](https://github.com/real2gym/Real2Gym) · [Code](https://github.com/real2gym/R2G_Agent) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/real2gym.json)

<a id="paper-code4scene"></a>

[2026-09] ✅ [Code4Scene: Benchmarking Coding Agents for Constructing and Editing 3D Scenes](https://arxiv.org/abs/2609.36777) · [Code](https://github.com/SimWorld-AI/Code4Scene) · [Project](https://simworld-ai-code4scene.static.hf.space) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code4scene.json)

Protocols: [Code4Scene](docs/benchmarks.md#benchmark-code4scene--benchmark-code4scene)

<a id="paper-gpuphysbench"></a>

[2026-09] ❌ [GPUPhysBench: Benchmarking Coding Agents for Correct and Efficient GPU Physics Simulation](https://arxiv.org/abs/2609.35639) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gpuphysbench.json)

Protocols: [GPUPhysBench](docs/benchmarks.md#benchmark-gpuphysbench--benchmark-gpuphysbench)

<a id="paper-worldagent"></a>

[2026-09] ❌ [WorldAgent: Verification-Guided Agentic Physical World Construction](https://arxiv.org/abs/2609.33208) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldagent.json)

<a id="paper-harmony"></a>

[2026-09] ✅ [HARMONY: Hierarchical Agentic Reasoning for MONocular Image-to-Scene Synthesis](https://arxiv.org/abs/2609.26793) · [Project](https://cwchenwang.github.io/harmony/) · [Code](https://github.com/ShufanSun/harmony-release) · [Data](https://huggingface.co/datasets/ShufanSun/harmony) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/harmony.json)

<a id="dataset-harmony--dataset-harmony300"></a>

- Dataset: HARMONY300 — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/harmony.json)

Protocols: [HARMONY300](docs/benchmarks.md#benchmark-harmony--benchmark-harmony300)

<a id="paper-game-director"></a>

[2026-09] ✅ [GameDirector: Decoupling Gameplay Logic from Rendering for Player-Configurable Game World Models](https://arxiv.org/abs/2609.25652) · [Project](https://jimntu.github.io/gamedirector/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/game-director.json)

<a id="paper-coder"></a>

[2026-09] ✅ [Code Plans, Diffusion Renders: Open-Ended Generative World Modeling](https://arxiv.org/abs/2609.26458) · [Project](https://becauseimbatman0.github.io/CoDeR) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/coder.json)

<a id="paper-bvb"></a>

[2026-09] ✅ [BVB: Benchmarking Agentic Video Understanding via Programmatic Reconstruction in Blender](https://arxiv.org/abs/2609.15478) · [Code](https://github.com/yoloytang/BVB) · [Project](https://yoloytang.me/BVB/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/bvb.json)

Protocols: [BVB / Blender-VideoBench](docs/benchmarks.md#benchmark-bvb--benchmark-bvb-blender-videobench)

<a id="paper-recursive-cwm"></a>

[2026-09] ❌ [Recursive Code World Models: Building Complex Worlds through Recursive Scene Programs](https://arxiv.org/abs/2609.11499) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/recursive-cwm.json)

<a id="paper-programmable-world-model"></a>

[2026-09] ✅ [Programmable World Model](https://arxiv.org/abs/2609.10540) · [Project](https://alaya-lab.github.io/pwm) · [Code](https://github.com/AlayaLab/pwm) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/programmable-world-model.json)

Protocols: [CombatStateBench](docs/benchmarks.md#benchmark-programmable-world-model--benchmark-combatstatebench)

<a id="paper-veriphy"></a>

[2026-09] ❌ [VeriPhy: Agentic Physical Reasoning for World Model Evaluation and Refinement](https://arxiv.org/abs/2609.03153) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/veriphy.json)

<a id="paper-cwm-topology-reach"></a>

[2026-08] ✅ [An Enclosed Mode Is a Gauge Choice: Topology Relative to Reach in Certified Code World Models](https://arxiv.org/abs/2608.28541) · [Code](https://github.com/JaviMaligno/code-world-models) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cwm-topology-reach.json)

<a id="paper-code-as-worlds"></a>

[2026-08] ✅ [Code as Worlds: Agentic Discovery of Executable World Representations for Physical Reasoning](https://arxiv.org/abs/2608.27549) · [Project](https://mirros-lab.github.io/code-as-world) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code-as-worlds.json)

<a id="paper-code-world-model"></a>

[2026-08] ✅ [Code World Model: Coding Agent as World Brain](https://arxiv.org/abs/2608.25927) · [Code](https://github.com/buaacyw/code-world-model) · [Project](https://buaacyw.github.io/cwm/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code-world-model.json)

<a id="paper-cwm-omitted-mode"></a>

[2026-08] ✅ [An Omitted Mode Is a Rare Rule: The Sampling-Verification Danger Law in Continuous Code World Models](https://arxiv.org/abs/2608.17956) · [Code](https://github.com/JaviMaligno/code-world-models) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cwm-omitted-mode.json)

<a id="paper-vibeworlding"></a>

[2026-08] ✅ [VibeWorlding: Can Multimodal Agents Construct 3D Open Worlds End-to-End?](https://arxiv.org/abs/2608.15265) · [Project](https://usail-hkust.github.io/VibeWorlding-Gym/) · [Code](https://github.com/usail-hkust/VibeWorlding-Gym) · [Data](https://huggingface.co/datasets/usail-hkust/VWE-Bench) · [Weights](https://huggingface.co/collections/usail-hkust/vibeworlder) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/vibeworlding.json)

<a id="dataset-vibeworlding--dataset-vwe-bench"></a>

- Dataset: VWE-BENCH — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/vibeworlding.json)

Protocols: [VWE-Bench](docs/benchmarks.md#benchmark-vibeworlding--benchmark-vwe-bench)

<a id="paper-twin"></a>

[2026-08] ✅ [Twin: Playing an Unknown Game with a Test-Time Digital Twin](https://arxiv.org/abs/2608.14490) · [Project](https://arc-agi-3-twin.vercel.app/) · [Code](https://github.com/Alexyskoutnev/TWIN-ARC-AGI-3) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/twin.json)

<a id="paper-tycho"></a>

[2026-07] ✅ [Tycho: Active Abstraction with Programmatic World Models for ARC-AGI-3](https://arxiv.org/abs/2607.28287) · [Code](https://github.com/NIMI-research/Tycho) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/tycho.json)

<a id="paper-videococo"></a>

[2026-07] ✅ [VideoCoCo: Code-as-CoT for Physically-Consistent Video Generation via an Agentic Dual-Engine System](https://arxiv.org/abs/2607.27380) · [Code](https://github.com/micky-li-hd/VideoCoCo) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/videococo.json)

<a id="paper-visualpatchworld"></a>

[2026-07] ✅ [VisualPatchWorld: Code World Models as Latent Structured Representations for Planning](https://arxiv.org/abs/2607.25236) · [Code](https://github.com/HKBU-KnowComp/VisualPatchWorld/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/visualpatchworld.json)

<a id="paper-gs-agent"></a>

[2026-07] ✅ [GS-Agent: Creating 4D Physical Worlds With Generative Simulation](https://arxiv.org/abs/2607.21522) · [Project](https://umass-embodied-agi.github.io/gs-agent/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gs-agent.json)

<a id="paper-cwm-play-adequacy"></a>

[2026-07] ✅ [When a Verified World Model Still Loses: Play-Adequacy vs Prediction-Accuracy in LLM-Synthesized Code World Models](https://arxiv.org/abs/2607.14169) · [Code](https://github.com/JaviMaligno/code-world-models) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cwm-play-adequacy.json)

<a id="paper-world-time-compute"></a>

[2026-07] ✅ [World-Time Compute with Verified Code World Models](https://arxiv.org/abs/2609.09163) · [Code](https://github.com/quome-cloud/openworld) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/world-time-compute.json)

<a id="paper-simworlds"></a>

[2026-07] ✅ [SimWorlds: A Multi-Agent System for Dynamic 3D Scene Creation](https://arxiv.org/abs/2607.01766) · [Project](https://dynsimworlds.github.io) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/simworlds.json)

Protocols: [4DBuildBench](docs/benchmarks.md#benchmark-simworlds--benchmark-4dbuildbench)

<a id="paper-gamecraft-bench"></a>

[2026-06] ✅ [GameCraft-Bench: Can Agents Build Playable Games End-to-End in a Real Game Engine?](https://arxiv.org/abs/2606.17861) · [Project](https://tongxuluo.github.io/gamecraft-bench-website/) · [Code](https://github.com/FreedomIntelligence/gamecraft-bench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gamecraft-bench.json)

Protocols: [GameCraft-Bench](docs/benchmarks.md#benchmark-gamecraft-bench--benchmark-gamecraft-bench)

<a id="paper-worldcoder-bench"></a>

[2026-06] ✅ [WorldCoder-Bench: Benchmarking Physically Grounded 3D World Synthesis](https://arxiv.org/abs/2606.01869) · [Project](https://github.com/shuolucs/WorldCoder-Bench) · [Data](https://huggingface.co/datasets/shuolucs/WorldCoder-Bench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldcoder-bench.json)

<a id="dataset-worldcoder-bench--dataset-worldcoder-bench"></a>

- Dataset: WorldCoder-Bench — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldcoder-bench.json)

Protocols: [WorldCoder-Bench (StateProbe)](docs/benchmarks.md#benchmark-worldcoder-bench--benchmark-worldcoder-bench-stateprobe)

<a id="paper-mpmworlds"></a>

[2026-06] ✅ [MPMWorlds: Material-Point-Method Simulations for Inferring and Extrapolating Physical Dynamics](https://arxiv.org/abs/2606.01538) · [Project](https://zzigak.github.io/mpmworlds/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/mpmworlds.json)

<a id="dataset-mpmworlds--dataset-mpmworlds"></a>

- Dataset: MPMWorlds — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/mpmworlds.json)

Protocols: [MPMWorlds](docs/benchmarks.md#benchmark-mpmworlds--benchmark-mpmworlds)

<a id="paper-3dcodebench"></a>

[2026-05] ✅ [3DCodeBench: Benchmarking Agentic Procedural 3D Modeling Via Code](https://arxiv.org/abs/2606.01057) · [Code](https://github.com/gaoypeng/3dcodebench) · [Project](https://www.3dcodebench.com/) · [Data](https://huggingface.co/datasets/YipengGao/3DCodeBench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3dcodebench.json)

<a id="dataset-3dcodebench--dataset-3dcodebench"></a>

- Dataset: 3DCodeBench — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/3dcodebench.json)

Protocols: [3DCodeBench / 3DCodeArena](docs/benchmarks.md#benchmark-3dcodebench--benchmark-3dcodebench-3dcodearena)

<a id="paper-gamecwm-distillation"></a>

[2026-05] ❌ [Distilling Game Code World Model Generation into Lightweight Large Language Models](https://arxiv.org/abs/2605.24375) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gamecwm-distillation.json)

<a id="paper-scene-code"></a>

[2026-05] ✅ [SceneCode: Executable World Programs for Editable Indoor Scenes with Articulated Objects](https://arxiv.org/abs/2605.19587) · [Project](https://scene-code.github.io/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/scene-code.json)

<a id="paper-chronoagentic"></a>

[2026-05] ✅ [ChronoAgentic: A Code-based Multi-Agent World Simulator for Physically Grounded Simulation Construction](https://arxiv.org/abs/2605.14398) · [Project](https://uwsbel.github.io/chrono-agentic-website/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/chronoagentic.json)

<a id="paper-simworld-studio"></a>

[2026-05] ❌ [SimWorld Studio: Automatic Environment Generation with Evolving Coding Agent for Embodied Agent Learning](https://arxiv.org/abs/2605.09423) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/simworld-studio.json)

<a id="paper-jutulgpt"></a>

[2026-02] ✅ [Agentic Scientific Simulation: Execution-Grounded Model Construction and Reconstruction](https://arxiv.org/abs/2603.00214) · [Code](https://github.com/SINTEF-agentlab/JutulGPT) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/jutulgpt.json)

<a id="paper-code2worlds"></a>

[2026-02] ✅ [Code2Worlds: Empowering Coding LLMs for 4D World Generation](https://arxiv.org/abs/2602.11757) · [Code](https://github.com/AIGeeksGroup/Code2Worlds) · [Project](https://aigeeksgroup.github.io/Code2Worlds) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code2worlds.json)

Protocols: [Code4D](docs/benchmarks.md#benchmark-code2worlds--benchmark-code4d)

<a id="paper-code2world"></a>

[2026-02] ✅ [Code2World: A GUI World Model via Renderable Code Generation](https://arxiv.org/abs/2602.09856) · [Project](https://amap-ml.github.io/Code2World/) · [Code](https://github.com/AMAP-ML/Code2World) · [Weights](https://huggingface.co/GD-ML/Code2World) · [Data](https://huggingface.co/datasets/GD-ML/AndroidCode) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code2world.json)

<a id="dataset-code2world--dataset-androidcode"></a>

- Dataset: AndroidCode — [Source record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code2world.json)

<a id="paper-debugging-cwm"></a>

[2026-02] ❌ [Debugging code world models](https://arxiv.org/abs/2602.07672) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/debugging-cwm.json)

<a id="paper-swe-world"></a>

[2026-02] ✅ [SWE-World: Building Software Engineering Agents in Docker-Free Environments](https://arxiv.org/abs/2602.03419) · [Code](https://github.com/RUCAIBox/SWE-World) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/swe-world.json)

<a id="paper-general-game-playing"></a>

[2025-10] ❌ [Code World Models for General Game Playing](https://arxiv.org/abs/2510.04542) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/general-game-playing.json)

<a id="paper-cwm-meta"></a>

[2025-09] ✅ [CWM: An Open-Weights LLM for Research on Code Generation with World Models](https://arxiv.org/abs/2510.02387) · [Code](https://github.com/facebookresearch/cwm) · [HF Paper](https://huggingface.co/papers/2510.02387) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/cwm-meta.json)

<a id="paper-poe-world"></a>

[2025-05] ✅ [PoE-World: Compositional World Modeling with Products of Programmatic Experts](https://papers.neurips.cc/paper_files/paper/2025/hash/262dd62fd1bbb30d6a6b4d578f5e65ff-Abstract-Conference.html) · [arXiv](https://arxiv.org/abs/2505.10819) · [Project](https://topwasu.github.io/poe-world) · [Code](https://github.com/topwasu/poe-world) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/poe-world.json)

<a id="paper-blendergym"></a>

[2025-04] ✅ [BlenderGym: Benchmarking Foundational Model Systems for Graphics Editing](https://arxiv.org/abs/2504.01786) · [Code](https://github.com/richard-guyunqi/BlenderGym-Open) · [Project](https://blendergym.github.io/) · [Data](https://huggingface.co/datasets/richard-guyunqi/BG_bench_data) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/blendergym.json)

Protocols: [BlenderGym](docs/benchmarks.md#benchmark-blendergym--benchmark-blendergym)

<a id="paper-planning-formalizers-survey"></a>

[2025-03] ❌ [LLMs as Planning Formalizers: A Survey for Leveraging Large Language Models to Construct Automated Planning Models](https://arxiv.org/abs/2503.18971) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/planning-formalizers-survey.json)

<a id="paper-factorsim"></a>

[2024-09] ✅ [FactorSim: Generative Simulation via Factorized Representation](https://arxiv.org/abs/2409.17652) · [Project](https://cs.stanford.edu/~sunfanyun/factorsim/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/factorsim.json)

<a id="paper-real2code"></a>

[2024-06] ✅ [Real2Code: Reconstruct Articulated Objects via Code Generation](https://arxiv.org/abs/2406.08474) · [Project](https://real2code.github.io/) · [Code](https://github.com/MandiZhao/real2code) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/real2code.json)

<a id="paper-gif-mcts"></a>

[2024-05] ✅ [Generating Code World Models with Large Language Models Guided by Monte Carlo Tree Search](https://arxiv.org/abs/2405.15383) · [Project](https://sites.google.com/view/code-world-models/home) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/gif-mcts.json)

Protocols: [Code World Models Benchmark (CWMB)](docs/benchmarks.md#benchmark-gif-mcts--benchmark-code-world-models-benchmark-cwmb)

<a id="paper-physdreamer"></a>

[2024-04] ✅ [PhysDreamer: Physics-Based Interaction with 3D Objects via Video Generation](https://physdreamer.github.io/) · [arXiv](https://arxiv.org/abs/2404.13026) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/physdreamer.json)

<a id="paper-scenecraft"></a>

[2024-03] ❌ [SceneCraft: An LLM Agent for Synthesizing 3D Scene as Blender Code](https://arxiv.org/abs/2403.01248) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/scenecraft.json)

<a id="paper-worldcoder"></a>

[2024-02] ✅ [WorldCoder, a Model-Based LLM Agent: Building World Models by Writing Code and Interacting with the Environment](https://arxiv.org/abs/2402.12275) · [Code](https://github.com/haotang1995/WorldCoder) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/worldcoder.json)

<a id="paper-holodeck"></a>

[2023-12] ✅ [Holodeck: Language Guided Generation of 3D Embodied AI Environments](https://openaccess.thecvf.com/content/CVPR2024/papers/Yang_Holodeck_Language_Guided_Generation_of_3D_Embodied_AI_Environments_CVPR_2024_paper.pdf) · [arXiv](https://arxiv.org/abs/2312.09067) · [Code](https://github.com/allenai/Holodeck) · [Project](https://yueyang.ai/holodeck/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/holodeck.json)

<a id="paper-robogen"></a>

[2023-11] ✅ [RoboGen: Towards Unleashing Infinite Data for Automated Robot Learning via Generative Simulation](https://arxiv.org/abs/2311.01455) · [Code](https://github.com/Genesis-Embodied-AI/RoboGen) · [Project](https://robogen-ai.github.io/) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/robogen.json)

<a id="paper-csg-recovery-survey"></a>

[2023-05] ❌ [A Survey of Methods for Converting Unstructured Data to CSG Models](https://arxiv.org/abs/2305.01220) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/csg-recovery-survey.json)

<a id="paper-neurosymbolic-graphics-survey"></a>

[2023-04] ❌ [Neurosymbolic Models for Computer Graphics](https://arxiv.org/abs/2304.10320) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/neurosymbolic-graphics-survey.json)

<a id="paper-world-programs"></a>

[2019-12] ❌ [World Programs for Model-Based Learning and Planning in Compositional State and Action Spaces](https://arxiv.org/abs/1912.13007) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/world-programs.json)

<a id="paper-streamrender-h3"></a>

[Date TBC] ✅ [StreamRender-H3: Interactive Coding Worlds with Real-time Streaming Diffusion Render](https://nvlabs.github.io/Sana/Sol-Engine/StreamRender-H3/) · [Code](https://github.com/NVlabs/Sana/tree/sol-engine/models/streamrender_h3) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/streamrender-h3.json)

<a id="paper-streaming-cwm"></a>

[Date TBC] ✅ [Streaming Code World Model](https://github.com/TingtingLiao/streaming-code-world-model) · [Weights](https://huggingface.co/Luffuly/streaming-code-world-model) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/streaming-cwm.json)

<a id="paper-spoken-world"></a>

[Date TBC] ✅ [Spoken World](https://github.com/ryannli/spoken-world) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/spoken-world.json)

<a id="paper-h3-streaming-vae"></a>

[Date TBC] ✅ [H3 Streaming VAE Decoder: Training-Free Streaming without Future Latents](https://solarx-team.github.io/H3-Streaming-VAE-Decoder/) · [Code](https://github.com/SolarX-Team/H3-Streaming-VAE-Decoder) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/h3-streaming-vae.json)

<a id="paper-code-video-model"></a>

[Date TBC] ✅ [Code Video Model](https://code-video-model.github.io/tech_report.pdf) · [Project](https://code-video-model.github.io/) · [Code](https://github.com/code-video-model/CodeVideoModel) · [Data](https://huggingface.co/datasets/code-video-model/CodeVideoBench) · [Record](https://luocfprime.github.io/Awesome-Code-World-Model/papers/code-video-model.json)

Protocols: [CodeVideoBench](docs/benchmarks.md#benchmark-code-video-model--benchmark-codevideobench)

<a id="citation"></a>

## Citation

If you find this repository useful, please consider citing this list:

```bibtex
@misc{yang2026awesomecodewm,
    title = {Awesome-Code-World-Model},
    author = {Zihao Yang and Cheng Kai and Chaofan Luo and Shifeng Liu and Shaofeng Zhang},
    journal = {GitHub repository},
    url = {https://github.com/AzureRossi/Awesome-Code-World-Model},
    year = {2026},
}
```

Please cite the original papers. Export selections as BibTeX or CSV from the [interactive website](https://luocfprime.github.io/Awesome-Code-World-Model/), or copy individual citations.

## Acknowledgements

The format and structure of this repository are inspired by [Awesome-Interactive-World-Model](https://github.com/EasonTuT/Awesome-Interactive-World-Model). Special thanks to the authors for their fantastic work and well-curated list—be sure to check out their repository as well!

## Contributing & maintenance

With uv and Node.js installed, run `uv run cwm query 'scope:core code:yes' --ids` in a trusted checkout to search the current records. Use `uv run cwm --help` for available commands.

[Contributing](CONTRIBUTING.md) covers submission, review, development, discovery and deployment. See the [data guide](docs/data-guide.md) for scope, evidence and queries, [research taxonomy](docs/taxonomy.md) for reading questions, and [llms.txt](https://luocfprime.github.io/Awesome-Code-World-Model/llms.txt) for agent entry points.

## License

Repository code and original editorial content: [MIT](LICENSE). Papers and external resources belong to their respective authors and providers.
