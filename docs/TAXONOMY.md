# Taxonomy design for Code World Model and Code as Model

This catalog centers on the responsibilities of code in understanding and constructing worlds. Its unit of classification is the research contribution. Building on the research-question-oriented organization of Awesome Interactive World Model, it distinguishes objectives, mechanisms and evaluation evidence.

<div id="本轮判断与调整-2026-12-19"></div>

## Review and adjustments (2026-12-19)

- The catalog contained 317 records, 18 research categories and seven required comparison dimensions at this review. The former Streaming decoder infrastructure category was merged into Alternative representations & decoder components. H3 Streaming VAE Decoder retains its primary position under Related perspectives and is indexed by Streaming worlds, renderers & decoders (`d_streaming`).
- Previously documented streaming delivery remains in the optional `model.inference_acceleration.techniques` field, using `streaming` and `world_streaming`. Delivery is an optional attribute. Establishing inference acceleration requires source evidence, and streaming delivery alone establishes neither acceleration nor real-time interaction. The legacy `delivery` query remains available.
- Representative works with specific rationales were added in Scientific & engineering simulation, Executable verification, Software execution worlds, and Alternative representations & decoder components. 🌟 marks reading entry points for the research questions.
- Research direction identifies Generation, Understanding or Related perspectives. Collection scope independently identifies Core, Earlier foundations or Adjacent / peripheral. Related perspectives can provide contrasts that clarify the research boundary, and Generation and Understanding can include peripheral works.
- The dataset index records the names, origin, access and scale supported by sources. Public subsets and the full corpus described by a paper are recorded separately. Unconfirmed access remains `unknown`.

<div id="历史调整-2026-12-08"></div>

## Historical adjustments (2026-12-08)

**The two main directions and the primary-category-plus-cross-categories rule were retained.** All 12 earlier category IDs and anchors were preserved. Five broad categories were split by research bottleneck, and Code as supervision and Surveys were introduced, bringing the historical total to 19 categories. Separate categories are appropriate when research questions and success criteria differ, even if the works share code generation as a technique.

- **Playable worlds split into two categories.** Persistent & playable worlds retains hybrid world models in which code maintains state and rules and a generative model produces observations. Interactive worlds and games constructed in code and rendered by conventional engines moved to Game & interactive world authoring. Examples include Code2Games, CEGame-Bench, OCTAVE, IGMWorld, PlayCraft and Spoken World. Their bottleneck is the gap between compilation and playability and does not require neural rendering.
- **Added appearance memory.** Persistent program state alone cannot ensure that a surface retains its appearance on a revisit. Eidetic CWM, M2R, MemoRenderer, MemCWM, Onto, UnboundRun and DriveBlox address this question and were grouped under Appearance memory & revisits. Following the separate Memory category in Awesome Interactive World Model, this category focuses on appearance memory within code worlds.
- **Code-guided video split into two categories.** Works that use agent-authored executable scenes as previsualization or planning moved to Code-directed video & previs, including VideoCoCo 🌟, PrevisWorld 🌟, CineCoder, VibePrevisBench, FilmFlow and CineU. The existing category became Generative rendering of code proxies and covers renderers, their training data and fidelity benchmarks. Examples include WorldRender 🌟 (paired proxy–video data across modalities and fidelity levels), SolarRenderer, WorldDraft, ProxyGenBench and PlayRender. Previs evaluates the plan, while generative rendering evaluates the fidelity of its realization. ClayBench and PrevisWorld explicitly separate errors from these two stages.
- **Added Code as supervision (PhysOPSD 🌟).** Verified, controllable programs provide privileged context, precise labels, verifiable rewards or distillation targets for video generation, VLMs or perception models during training. Spatial-Zero, Tempo-Zero, World-Time-Compute and PhysEvolve moved here, with CodingDINO and Code as Worlds cross-listed. The distinction from Worlds for agent learning follows the trained object. Environments, curricula and demonstration data for policy training belong to agent learning. Supervision for generative, perception or reasoning models belongs here.
- **Physical simulation split into two categories.** The original category became Physical 4D world synthesis, focused on executable contact, collisions and joints. Simulation in molecular dynamics, finite elements, ocean engineering, chemical processes and discrete-event systems moved to Scientific & engineering simulation, whose success criteria are numerical validity and domain correctness.
- **Inverse reconstruction split into two categories.** Visual inverse graphics asks whether a program reproduces observed geometry, layout, motion and camera. Its works include BVB, 4DCodeBench, MAVE 🌟, CodingDINO and SceneWright. Real-to-sim & system identification asks which mechanisms and parameters reproduce the behavior of the real system. Its works include MPMWorlds 🌟, Video2World, PhySimCode, MorphTwin, Code2RSI and AutoSim. The evaluation targets differ, with observations in the first category and extrapolation, interventions and behavior after contact in the second.
- **Other adjustments.** Executable physical reasoning became Executable reasoning to cover non-physical executable reasoning such as VideoCoS and Solve Vision with Code. Surveys & overviews was added under Related perspectives for the Code World Models and Generative Renderers surveys.
- **One primary category, with cross-listing for substantial contributions.** Every paper first occupies the category that best represents its main contribution. When it substantively addresses another research question, it may also appear in that category in the README. 🌟 appears only at the primary location. Review reduced cross-category relationships from 137 to 51, removing mostly cases where a technique was merely used. Appearance-memory works ceased to be routinely cross-listed under rendering, and scene construction alone ceased to qualify previs systems for the scene category. Cross-listing in rendering requires the paper to introduce or train a renderer or rendering interface, as in Matrix-Game 4.0, BoxWorld, FastCWM and CodeV.
- **Benchmark papers appear in both indexes.** The 49 papers whose main contribution was an evaluation protocol were marked `benchmark_paper`, including PrevisWorld, WorldDraft, BVB, Video2World and CEGame-Bench. They appear in their research categories and are listed by task group in the README's Benchmarks & Evaluation section. Named protocols in method papers, including WorldRender, PhysSpec and CodeMemBench, appear as suite links in the corresponding group without increasing the benchmark-paper count.
- **Datasets received a dedicated section.** Datasets, Harnesses & Streaming Systems was split into 📦 Datasets & Corpora and 🛠️ Harnesses & Streaming Systems. Papers whose main contribution is reusable data were marked `dataset_paper` and listed in full in the dataset section, including WorldRender 🌟, RFW-S, RFW-A, 3DCodeVerse and Davinci-Tool. MPMWorlds and PhySimCode provide reusable data and evaluation protocols and appear in both indexes. Evaluation-only datasets are indexed as benchmarks, as with Solver2System. Datasets in method papers are linked by name, such as ContextRenderer's WorldPrism, SolarRenderer's 136K paired corpus and DominoPlanner-100K. WorldRender retains rendering as its primary category and appearance memory as a cross-category. Its appearance-memory benchmark is a secondary contribution listed as a suite link.
- **Additional representative works.** At the maintainer's request, Code World Model 2.0, AnyGameRenderer, SolarRenderer, Matrix-Game 4.0 and StreamRender-H3 received 🌟. Works that established a research question or became a reference for it were also marked, including Programmable World Model, Eidetic CWM, CEGame-Bench, SceneCraft, BlenderGym, BVB, Video2World and the Code World Models survey. 🌟 identifies a reading entry point, with a brief rationale at each paper's category location. It conveys no quality ranking.
- **Two primary category corrections.** Ref-Renderer specifies the appearance of newly encountered instances through reference assets and contributes a rendering interface. It moved to rendering as its primary category, with appearance memory as a cross-category. Gradient-Aware CFD discovers turbulence closure models from data and moved to Real-to-sim & system identification.
- **Evidence boundaries.** The migration changed primary and cross-categories, retaining the original abstract, dimensions, resources and review dates. New records were checked against primary abstracts and official resources on 2026-12-08.

<div id="本轮判断与调整-2026-10-23"></div>

## Review and adjustments (2026-10-23)

**The two main directions and nine research questions were retained. The seven original dimensions still had overlapping meanings.** Generation and Understanding follow the main evaluation objective. Worlds for agent learning is an application-oriented research question and can overlap mechanism categories, motivating a primary contribution with multiple labels.

- **Research questions, resource types and comparison dimensions form distinct layers.** Benchmarks and datasets are cross-cutting resource indexes. Verification & evaluation narrowed to Executable verification, reserved for a contribution to verification itself. A general benchmark qualifies for a cross-category only when it contributes to that research question.
- **Classification by evaluation target.** CEGame-Bench moved to playable worlds, ExeWorldBench moved to physical simulation synthesis with inverse reconstruction as a cross-category, and BlenderGym moved to scene and asset programs because it evaluates graphical editing. The named benchmark protocols and sources were retained.
- **Interaction and delivery.** `interaction` describes supported edits or actions. The new `delivery` field described streaming observations or world expansion. H3 VAE supports streaming decoding and its interaction status is not applicable. Streaming CWM confirms streaming delivery and leaves interaction unconfirmed.
- **Evidence boundaries.** The new dimensions were migrated from existing labels without additional full-text reviews. Works lacking a previous streaming label were marked `unknown`. `curated_at` retained the source review date of 2026-10-21.
- **Clarified related dimensions.** Code role describes the responsibility of code and Representation describes the information carrier. Construction feedback became Refinement signal, retaining the previous `training` label and distinguishing training objectives from feedback during construction.

The README then listed each work in full once in its primary research category, with cross-category search in the website. Evaluation protocols moved to the separate Atlas with a compact README index. All 58 records were retained.

<div id="1-两条主线-按问题的方向分类"></div>

## 1. Two directions by research objective

**Code World Model / Generation.** A task, specification or intent leads to executable state, rules, physical processes or rendering conditions. The central question is what world should exist and how it should operate.

**Code as Model / Understanding.** Images, video, trajectories or descriptions of rules provide evidence for an executable explanation. Predictions, interventions, planning or verification establish the explanation's usefulness. The central question is which mechanism explains the observations.

The presence of code generation alone cannot establish a Generation classification. Video2World, NeoWorld-3 and Recursive Code World Models generate programs and belong to Understanding because their primary evaluation reconstructs worlds from visual evidence. Code as Worlds builds simulators, conducts physical reasoning and provides supervision. Its primary category is Executable reasoning, with cross-categories in real-to-sim, physical simulation and Code as supervision.

The two directions can form a loop from program generation through execution, observation, verification and program revision. A primary category and optional cross-categories keep paper counts deduplicated. Website category filters include cross-categories, and direction filters follow the primary research contribution.

<div id="2-细分类-每类对应一个研究瓶颈"></div>

## 2. Categories by research bottleneck

| Direction | Category | Research question | Representative works |
| --- | --- | --- | --- |
| Generation | Persistent & playable worlds | Who maintains off-screen state, rules and persistent action consequences? | Code World Model 🌟, Programmable World Model 🌟, Matrix-Game 4.0 🌟, BoxWorld, CS:WM, FastCWM |
| Generation | Appearance memory & revisits | Code persists state. What keeps surfaces consistent when they return to view? | Eidetic CWM 🌟, M2R, MemoRenderer, MemCWM, Onto |
| Generation | Generative rendering of code proxies | Can a renderer realize program-specified structure faithfully while completing unspecified appearance? | WorldRender 🌟, SolarRenderer 🌟, Code World Model 2.0 🌟, AnyGameRenderer 🌟, StreamRender-H3 🌟, WorldDraft, ProxyGenBench |
| Generation | Code-directed video & previs | Can an agent program layout, motion, physics and camera as an executable plan before pixel generation? | VideoCoCo 🌟, PrevisWorld 🌟, CineCoder, VibePrevisBench, ClayBench |
| Generation | Game & interactive world authoring | Does the generated program play, persist and respond as designed? | CEGame-Bench 🌟, Code2Games, OCTAVE, GameAnything, UniGameBench |
| Generation | Physical 4D world synthesis | Does the generated program instantiate functioning physical mechanisms beyond plausible motion? | Code2Worlds 🌟, SimWorlds, Text2Sim, WorldAgent, Code2Worlds-2, CodeHOI |
| Generation | Scientific & engineering simulation | Does generated simulation code deliver numerically valid, domain-correct results? | GPUPhysBench 🌟, Validated Multi-Physics Simulation 🌟, MechFoundry, ChatAtom, OceanCoder |
| Generation | Scene & asset programs | Does a scene have an editable, composable and compilable structure? | SceneCraft 🌟, BlenderGym 🌟, SceneCode, 3DCodeVerse, WorldSmith |
| Generation | Worlds for agent learning | Can a world serve as a training environment and develop with an agent's abilities? | RoboGen 🌟, FactorSim, SimWorld Studio, AgentGarten, RoboUniverse-10K |
| Generation | Code as supervision | What can verified, controllable programs teach neural models beyond the information available in pixels? | PhysOPSD 🌟, Spatial-Zero, PhysEvolve, TellusLoom, with cross-categories for CodingDINO and Code as Worlds |
| Understanding | Visual inverse graphics | Which program reproduces observed geometry, layout, motion and camera? | MAVE 🌟, BVB 🌟, 4DCodeBench, Recursive CWM, CodingDINO, SceneWright |
| Understanding | Real-to-sim & system identification | Which mechanisms and parameters reproduce real-system behavior? | MPMWorlds 🌟, Video2World 🌟, PhySimCode, NeoWorld-3, Code2RSI, AutoSim |
| Understanding | Executable reasoning | Can running a hypothesis support quantitative reasoning, measurement and intervention? | Code as Worlds 🌟, WorldSolver, SceneRuler, VideoCoS |
| Understanding | Rule induction & planning | Does an inferred state-transition model support decisions? | World Programs 🌟, GIF-MCTS 🌟, General Game Playing, PlaySmith, CodeWAM |
| Understanding | Executable verification | Which executable checks accept, reject or qualify a world hypothesis? | VeriPhy 🌟, SimAudit 🌟, TrajPhysBench, with cross-categories for WorldAgent, WorldSolver, PhysCodeGym and Code4Scene |

Related perspectives retains surveys, software execution world models (CWM 🌟), and alternative representations and decoder components (Holodeck 🌟, H3 Streaming VAE Decoder). H3 supports streaming decoding and has no world state or action transitions of its own.

### Cross-cutting indexes for benchmarks, data and infrastructure

The research directions describe objectives. Cross-cutting indexes describe what a work contributes for comparison or reuse. Video2World retains its Understanding category and BlenderWorld its Generation category, with both discoverable through the benchmark index.

| Benchmark group | Main evidence | Works |
| --- | --- | --- |
| Video reconstruction & inverse graphics | Preservation of geometry, motion and spatiotemporal facts from observations | 4DCodeBench, BVB, PhysCodeGym, Video2World |
| Procedural 3D creation & scene editing | Native scenes, spatial relations, satisfaction of specifications, and preservation of unedited elements | BlenderGym, 3DCodeBench, BlenderWorld, Code4Scene, Code4D, 4DBuildBench |
| Physical mechanisms, parameters & solvers | Parameter recovery, numerical correctness, physical measurements, counterfactuals and extrapolation | PhySimCode, PhysCodeGym, WorldSolver, GPUPhysBench, MPMWorlds, ExeWorldBench |
| Executable interaction, state & intervention | Task completion, compositions of mechanics, state persistence and behavior after edits | Video2World, ExeWorldBench, IGMBench, CEGame-Bench, SimCode4D, CombatStateBench, CWMB |
| Code-guided video generation | Control of composition and motion through programmable previs | CodeVideoBench |

Inputs, artifacts, scoring evidence and boundaries appear in the [Benchmark Atlas](BENCHMARKS.md). Named suites preserve the distinction between a paper and the protocol it proposes, such as Code2Worlds-2 and SimCode4D. Each stable paper ID counts once. Using an existing benchmark or reporting a metric alone is insufficient evidence that a paper proposes a new benchmark.

The data and infrastructure indexes include **Executable code & simulation corpora**, **Construction & verification harnesses**, and **Streaming worlds, renderers & decoders**. 3DCodeVerse contributes data and a harness. 3DCodeBench is a related benchmark. PhySimCode's full 160,614-record generated corpus and its public 2,430-record evaluation subset have separate release scales.

Streaming systems also require stage-specific interpretation. WorldStream expands a procedural world on demand, StreamRender-H3 generates pixels under engine conditions, and H3 Streaming VAE Decoder decodes generated latents into frames. On-demand spatial expansion is recorded as `world_streaming` in the optional inference/delivery information. The two causal video outputs are indexed as `streaming`. All three appear in `d_streaming`, independently of `interaction`, with speed measurements attributed to their respective stages.

<div id="3-七个必填比较维度"></div>

## 3. Seven required comparison dimensions

| Dimension | Question | Example values |
| --- | --- | --- |
| Code role | What does code do? | Scene construction, state transition, physical solver, visual proxy, executable hypothesis, verifier, learning environment, execution prediction target |
| World representation | Where does inspectable world information reside? | Scene program, state and rules, physical program and parameters, proxy video, world-transition program, execution trace, language |
| Dynamics authority | What determines the next state? | Explicit rules, numerical engine, hybrid mechanism, neural prediction, no dynamics model, unknown |
| Refinement signal | What refines the program or model? | Compilation/execution, visual critique, physical checks, trajectory fitting, task success, training objective. Training and construction-time feedback remain distinct. |
| Interaction contract | What can the user or agent change? | Offline replay, program editing, action-conditioned rollout, closed-loop interaction, not applicable, unknown |
| Evaluation target | What capabilities does the paper evaluate? | Executability, visual geometry, physical consistency, functional tasks, latency/throughput, reasoning/prediction |
| Domain | What world is modeled or explained? | Physical phenomena, embodied robotics, games, video, general worlds, software execution environments |

Dimension labels describe the mechanisms and evaluation targets documented in the source. A Physical fidelity label identifies a measurement target, independent of its results. The default records contain claims supported by abstracts or official project pages. Training objectives and feedback from execution during construction are recorded separately.

<div id="4-目录应当揭示的几个问题"></div>

## 4. Research questions revealed by the catalog

### 4.1 Persistent state and appearance memory

A program can persist an object's position or health throughout an episode. Consistent appearance when a neural renderer revisits the object requires its own mechanism. Conversely, stable video appearance alone cannot establish correct off-screen state, rules or causal outcomes. Mallea's object texture memory and Programmable World Model's non-visual state illustrate these two kinds of persistence.

### 4.2 Executable state organization and explanatory mechanisms

Motion scripts can supply strong spatiotemporal controls even when trajectories lack evidence of contact, conservation laws or a correct solver. Code2Worlds and Code2Worlds-2 illustrate a progression from visual motion to collisions, inertia, joints and closed-loop simulation. WorldSolver further treats the solver itself as the object to generate.

### 4.3 Neural rendering and complete world models

SolarRenderer transforms structural conditions into observations. Its connected state, physics and rules warrant separate examination. VideoCoCo and Code Video Model chiefly provide offline previs and rendering pipelines. Programmable World Model and Matrix-Game 4.0 emphasize persistent state or playable interaction. Shared video backbones alone cannot establish equivalent world-model capabilities.

### 4.4 Real-time measurements and scope

Record resolution, hardware count, generation steps, chunk length and whether encoding, decoding, networking and buffering are included.

- Streaming Code World Model's README reports 5.1 seconds to generate a 0.71-second chunk on one H200 and explicitly describes the setting as below real time.
- StreamRender-H3's official blog reports 218 ms for a single streaming diffusion render step on eight GB200s. The timing measures a component, and comparison with another system's input-to-display latency requires a matching measurement scope.
- Matrix-Game 4.0's abstract reports 480p / 60 FPS gameplay and 112 ms key-press-to-display latency on one RTX 5090, with 83 FPS steady-state throughput under another configuration. The record preserves each measurement's context.

These are author-reported results without independent reproduction by this project.

### 4.5 Uncertainty and identifiability in inverse problems

A video can admit multiple valid parameters or programs. Reproducing the observation window alone provides insufficient evidence for extrapolation or interventions. MPMWorlds distinguishes visual parameter inference from stable extrapolation. Work on Modelica illustrates how low-residual models may still violate energy constraints. VeriPhy supports abstention when evidence is insufficient. An uncertainty field may be added when supported by evidence specific to each paper.

### 4.6 Evaluate the world against its intended task

Video2World's functional correctness, CEGame-Bench's real-input gameplay tests and AgentGarten's learning applications show why visual resemblance, successful construction and task support require independent evidence. The catalog provides multidimensional comparisons across works and respects differences in experimental conditions.

<div id="5-名称边界与前序工作"></div>

## 5. Names, scope and earlier work

- **Code World Model: Coding Agent as World Brain** uses code to explicitly maintain a physical or interactive world. **CWM (Meta)** learns to predict software execution. The similarly named works study different objects.
- **Code2Worlds** and **Code2Worlds-2** are distinct works. Code2World in GUI research is a separate work.
- **Physis-Lang** primarily represents physical knowledge in language and belongs among adjacent representation methods. Agent involvement alone cannot establish that a work is a code world model.
- **VideoCoCo** was first submitted on 2026-07-29, before Coding Agent as World Brain on 2026-08-26. Its draft-conditioned video approach belongs in the collection.
- Earlier relevant works include World Programs (2019), RoboGen (2023), GIF-MCTS (2024) and FactorSim (2024). The `foundation` scope records research lineage independently of claims of priority or representative status.
- This review added SceneCraft (2024, the Blender code work), BlenderGym (2025) and 3DCodeBench (first submitted in 2026-05). SceneCraft uses coded scenes as intermediate control for video generation, and is a distinct paper from Layout-Guided 3D Scene Generation with a similar name.
- Holodeck and PhysDreamer provide references for scene generation and inverse physics. They lack the code-transition-function generation classification.

<div id="6-扩展规则"></div>

## 6. Extension rules

A new category should identify a research question that the existing dimensions cannot express. New papers normally use existing categories. The primary experiment objective determines the primary category. Additional substantive contributions receive cross-categories, and mechanisms receive dimensions. Classification disputes belong in a PR with relevant abstracts, sections or official documentation. Title-based candidates require human review before inclusion.

## 7. Optional V2 technical facts

The original directions, category IDs, cross-categories and seven dimensions keep their query semantics. A human-reviewed bibliography and classification suffice for formal inclusion. Additional technical modules can be reviewed as evidence becomes available.

- Task browsing is a separate navigation pilot grouped by construction, execution and observation, inference and reconstruction, utilization, verification and evaluation, and surveys. Task IDs are defined in the taxonomy and added only when the research contribution supports them. A survey's discussion of a technique is insufficient evidence of an implementation. Contribution records identify one primary contribution and any other substantiated roles.
- Model, conditioning, world, proxy, component, dataset and training-stage IDs identify local objects within each paper. Queries bind facts to the same target model, stage, data object or experiment. A training input, a generation target and evaluation evidence are separate conditioning roles. The optional `conditioning.required` field records whether a signal is explicitly mandatory for the named target and stage. Support for a signal alone cannot establish that requirement. Dataset purpose describes usage context, while a training stage references the actual training data sources. Public evaluation subsets do not establish public training data.
- A dataset may contain structured measures carrying units, scope and bounds. Its `scale_note` can preserve earlier scale text. Training ratios carry their sampling basis. Complete distributions with a common basis are checked against a sum of one. Code components, weights and data subsets carry object-specific release facts and references to registered resources. Their historical release, coverage, access, remaining plans and current link reachability are independent fields.
- Evaluation groups bind the suite/version, task, split, comparison label and citation to the same experimental context. Named method variants retain their original labels. A stable arXiv ID or DOI supports direct catalog matching, and title or label matches provide candidates for review.
- Missing fields indicate uncollected information. `unknown` indicates a checked fact whose value is uncertain, `not_reported` indicates non-disclosure in checked relevant sources, and `not_applicable` identifies a fact outside the documented scope. Explicit `false` represents a confirmed negative. Open technical vocabularies permit `other` with the original term, rationale and evidence. Aliases and retired IDs resolve to canonical terms. Strict parent relationships permit a parent query to include documented descendants, for example distillation includes step distillation.
- Bibliographic verification and `module_coverage` are independent. Coverage uses `not_checked`, `partial`, `reviewed` and `not_applicable` with scope and evidence. An absent coverage record means unrecorded. Existing reviews retain their original scope. A new public technical fact requires a scoped review; critical release and comparison records carry direct source locations. Only human review can move a draft into the verified catalog.

The source vocabulary lives in `data/taxonomy.json`, structural definitions in `schema/paper.schema.json`, and cross-reference checks in `scripts/catalog.py` and `scripts/facts.py`. The sole paper source remains `data/papers/<id>.yaml`.
