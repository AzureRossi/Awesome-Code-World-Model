<div align="center">
<h1>Awesome Code World Model</h1>
<p><b>Research on building, understanding and using executable worlds.</b></p>
<img src="site/banner.svg" width="100%" alt="Awesome Code World Model research map: code constructs worlds and explains observations.">
<p><a href="https://azurerossi.github.io/Awesome-Code-World-Model/"><img src="site/browse.svg" width="248" height="40" alt="Open the research library"></a></p>
<p><b>312 papers &amp; projects</b> · <b>97 benchmark protocols</b> · <b>31 datasets</b><br>Collection updated 2026-12-19</p>
<p><a href="https://azurerossi.github.io/Awesome-Code-World-Model/">Paper Index</a> · <a href="https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy">Taxonomy</a></p>
</div>

Awesome Code World Model tracks papers, benchmarks, and datasets where code builds, simulates, or explains worlds. Every entry lives as a structured YAML record in this repository and is published to the [web library](https://azurerossi.github.io/Awesome-Code-World-Model/).

## Browsing the library

The site has two views of the collection.

The **[Paper Index](https://azurerossi.github.io/Awesome-Code-World-Model/)** holds every indexed paper and project. It is the main workspace for searching, filtering, and comparing work: you can switch between list and table layouts, jump along the publication timeline, or check the Trending rail for papers gaining GitHub stars and Hugging Face upvotes over a chosen window. Search accepts plain text, arXiv IDs, and links alongside structured queries with autocomplete (`Ctrl+Space`), boolean logic (`and`, `or`, `not`), and field checks (`exists(...)`, `missing(...)`). If you prefer clicking over writing expressions, the filter dialog covers tracks, domains, linked code/data/weights, and recorded technical details. From any result set you can customize visible fields, add papers to the comparison tray to inspect them side by side (with a differences-only toggle), copy a shareable link or Markdown summary, or export BibTeX, CSV, and JSON.

The **[Taxonomy](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy)** is a reading guide. It groups papers, benchmark protocols, and datasets by research question across six tabs (Generation, Understanding, Applications, Benchmarks, Datasets, and Surveys), pairing each topic with short editorial notes so you can get your bearings in a subfield before reading individual records.

## News & updates

[RSS](https://azurerossi.github.io/Awesome-Code-World-Model/feed.xml) · [JSON Feed](https://azurerossi.github.io/Awesome-Code-World-Model/feed.json) · [Collection news (JSON)](https://azurerossi.github.io/Awesome-Code-World-Model/news.json)

🧭 **[2026-12-21]** We updated the **Paper Index** so you and your agent can use the same queries to filter and compare papers.

📚 **[2026-12-08]** We launched **Awesome Code World Model**, a collection of papers on executable world models. · [GitHub](https://github.com/AzureRossi/Awesome-Code-World-Model)

🌍 **[2026-12-07]** We released [WorldRender](https://azurerossi.github.io/Awesome-Code-World-Model/?paper=worldrender), a multimodal, **multi-fidelity** proxy dataset with local revisit trajectories for training proxy-conditioned world model **memory**. · [arXiv](https://arxiv.org/abs/2612.11702) · [HF paper](https://huggingface.co/papers/2612.11702) · [GitHub](https://github.com/TencentARC/WorldRender) · [Project](https://luocfprime.github.io/WorldRender/) · [Data](https://www.modelscope.cn/datasets/WorldRender-team/WorldRender)

🎬 **[2026-12-01]** We released [PrevisWorld](https://azurerossi.github.io/Awesome-Code-World-Model/?paper=previsworld), a benchmark for agentic video creation through **multi-level 3D previsualization**. · [arXiv](https://arxiv.org/abs/2612.02018) · [HF paper](https://huggingface.co/papers/2612.02018) · [GitHub](https://github.com/PrevisWorld/PrevisWorld) · [Project](https://previsworld.github.io/) · [Data](https://github.com/PrevisWorld/PrevisWorld/tree/main/data)

## Using with an agent

> [!TIP]
> The site publishes machine-readable endpoints so coding and research agents can query the same catalog you see in the browser: [Agent guide](https://azurerossi.github.io/Awesome-Code-World-Model/llms.txt) · [Data index](https://azurerossi.github.io/Awesome-Code-World-Model/index.json) · [Full catalog](https://azurerossi.github.io/Awesome-Code-World-Model/papers.json) · [Query examples](.agents/skills/query-papers/SKILL.md).

To have an agent search and verify papers, point it at `llms.txt`:

```text
Read https://azurerossi.github.io/Awesome-Code-World-Model/llms.txt.
Which papers define a benchmark and link to code?
Search `exists(technical_details.benchmarks) and code.linked == True`.
Check whether the linked code implements the evaluation protocol. Return
paper and protocol IDs, source links and any gaps in the evidence.
```

To add a paper or fix an existing record, use the [add-paper skill](.agents/skills/add-paper/SKILL.md) with your agent:

```text
Paper: [paper URL]

Use a trusted checkout of https://github.com/AzureRossi/Awesome-Code-World-Model and follow
https://github.com/AzureRossi/Awesome-Code-World-Model/blob/main/.agents/skills/add-paper/SKILL.md
Check for duplicates and verify facts against primary sources. Prepare a new
record or correction. Show me the tracks, optional topic placements, sources,
uncertainties, validation results and diff. Wait for my authorization before
pushing to my fork or opening a PR. Keep incomplete work in draft.
```

You can also [suggest a paper with one link](https://github.com/AzureRossi/Awesome-Code-World-Model/issues/new?template=quick.yml), read the [independent review workflow](.agents/skills/review-paper/SKILL.md), or check the [contribution guide](CONTRIBUTING.md).

## Taxonomy

> [!NOTE]
> Papers can belong to multiple topics, and each count includes its subtopics (counting papers in most tabs, and individual protocols or datasets under Benchmarks and Datasets).

### [Generation](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation) (34)

The same description of a room can guide a video renderer, define a scene for a physics
simulator or become a game a player can explore. Each use calls for different parts of
the world to be specified in code.

- [Interactive Worlds](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=interactive-worlds) (10)
  - [Persistent State & Rules](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=persistent-state-rules) (3)
  - [Game Authoring & Playability](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=game-authoring-playability) (1)
  - [Agent Environment Construction](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=agent-environment-construction) (6)
- [Code-Guided Visual Generation](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=code-guided-visual-generation) (13)
  - [Video Planning & Previsualization](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=video-planning-previsualization) (5)
  - [Proxy-conditioned Rendering](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=proxy-conditioned-rendering) (5)
  - [Appearance Persistence & Revisits](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=appearance-persistence-revisits) (2)
  - [Programmatic Video Editing](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=programmatic-video-editing) (2)
- [Simulation](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=simulation) (8)
  - [Physical Scene Simulation](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=physical-scene-simulation) (5)
  - [Scientific & Engineering Simulation](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=scientific-engineering-simulation) (3)
- [Scene & Asset Programs](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=scene-asset-programs) (3)
  - [Open-ended World Expansion](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=generation&node=open-ended-world-expansion) (1)

### [Understanding](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding) (15)

Generation writes code to produce a world; understanding runs the arrow backward. Given
images, videos, or interaction traces, the goal is to recover an executable model that explains
what happened and still holds up when you extrapolate or intervene.

- [World Reconstruction](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=world-reconstruction) (6)
  - [Inverse Graphics](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=inverse-graphics) (3)
  - [Real-to-Sim & System Identification](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=real-to-sim-identification) (3)
- [Rule Induction](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=rule-induction) (6)
  - [Computational Environment Recovery](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=computational-environment-recovery) (3)
- [Model Validation & Reliability](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=model-reliability) (3)
  - [Identifiability & Coverage](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=identifiability-coverage) (2)
  - [Behavioral & Planning Adequacy](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=understanding&node=planning-adequacy) (1)

### [Applications](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=applications) (19)

Once a world exists as runnable code, it stops being the end product and becomes a tool.
Systems can execute it to reason about counterfactuals, search over candidate actions, train
policies inside generated curricula, or audit other agents and benchmarks.

- [Reasoning & Prediction](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=applications&node=executable-reasoning) (1)
- [Planning & Decision Making](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=applications&node=planning-world-models) (5)
- [Learning & Supervision](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=applications&node=learning-executable-worlds) (10)
  - [Agent Environments & Curricula](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=applications&node=agent-environments-curricula) (5)
  - [Program-derived Supervision](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=applications&node=program-derived-supervision) (5)
- [Evaluation & Verification](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=applications&node=executable-verification) (4)
  - [Agent & Policy Evaluation](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=applications&node=policy-evaluation) (2)

### [Benchmarks](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks) (20)

Evaluating executable worlds is tricky because a single score rarely tells the whole story: code
can compile without being playable, video can look sharp while violating physics, and a model
can ace offline transitions yet fail in closed-loop play. One paper often introduces several
protocols to pry those failure modes apart.

- [Generation](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmarks-generation) (10)
  - [Playable Worlds](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-game-interaction) (2)
  - [Proxy-guided Video and Revisits](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-rendering) (5)
  - [Physical and Numerical Construction](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-solver-construction) (3)
- [Understanding](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmarks-understanding) (7)
  - [Observation Reconstruction](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-inverse-graphics) (3)
  - [Physical Identification](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmark-physical-identification) (4)
- [Applications](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=benchmarks&node=benchmarks-applications) (3)

### [Datasets](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets) (11)

Data is often the quiet bottleneck behind code world models: training a proxy-conditioned
renderer needs aligned proxy and RGB trajectories, while training code generators needs
verified, editable scene programs. One recurring catch in the literature is access: a public
evaluation split does not mean the full training corpus is downloadable.

- [Generation](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=datasets-generation) (5)
  - [Paired Proxy and Observation Data](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=generation-paired-data) (2)
    - [Main Proxy–Video Training Corpus](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=worldrender-main-training-data) (1)
    - [Paired Multi-view Observations](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=paired-multiview-data) (1)
  - [Rendering Evaluation Data](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=generation-rendering-evaluation-data) (2)
  - [Executable Program Corpora](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=generation-executable-corpora) (1)
- [Understanding](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=datasets-understanding) (5)
  - [Physical Observation and Evaluation Data](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=understanding-physical-observation-data) (2)
  - [Scene Observation Data](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=understanding-scene-observation-data) (3)
- [Applications](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=datasets&node=datasets-applications) (1)

### [Surveys](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys) (8)

Each survey frames the literature through its own taxonomy, scope, and cutoff date. They are
useful for comparing perspectives, though details about any specific system should still be
checked against its original paper.

- [Code Responsibilities](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-cwm-survey) (1)
- [Upstream Specifications and Rendering](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-generative-renderers-survey) (1)
- [Code as a Production Interface](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-coding2anything) (1)
- [Graphics Agents](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-agentic-graphics-survey) (1)
- [Neurosymbolic Graphics Programs](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-neurosymbolic-graphics-survey) (1)
- [Formal Planning Models](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-planning-formalizers-survey) (1)
- [Executable 3D Representations](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-3d-coding-survey) (1)
- [Constructive Solid Geometry Recovery](https://azurerossi.github.io/Awesome-Code-World-Model/?mode=taxonomy&tab=surveys&node=survey-csg-recovery-survey) (1)

## Citation

If this collection helps your research, please cite [CITATION.cff](CITATION.cff) alongside the original papers you use.

## Acknowledgements

[Awesome Interactive World Model](https://github.com/EasonTuT/Awesome-Interactive-World-Model) inspired the design of this collection.

## License

[MITNC-1.0](LICENSE) covers the code and original editorial content. Papers and external resources belong to their authors and providers.
