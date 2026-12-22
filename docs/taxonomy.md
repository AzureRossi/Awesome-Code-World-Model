# Research taxonomy

Discovery contains every formally admitted work, including works for which no reading position has been selected. Taxonomy offers a curated navigation through research questions. Paper facts live in [paper records](../data/papers/), reading choices in [curation files](../data/taxonomy), and controlled technical terms in [vocabularies](../data/vocabularies.yaml). These sources are reviewed independently. See the [data guide](data-guide.md) for how records and evidence are interpreted.

[Static curated reading directory](../README.md#taxonomy) · [Complete static Discovery](../README.md#discovery)

## 1. Two directions by research objective

**Generation.** A task, specification or intent leads to executable state, rules, physical processes or rendering conditions. The central question is what world should exist and how it should operate.

**Understanding.** Images, video, trajectories or descriptions of rules provide evidence for an executable explanation. Predictions, interventions, planning or verification establish the explanation's usefulness. The central question is which mechanism explains the observations.

The [paper track](data-guide.md) describes the main output of a work. Direction describes its research objective. Track selection never assigns a paper or object to a curated node. A single work may address several questions. Evidence for node membership comes from the work's research objective, contribution and demonstrated success criteria. Papers can remain Discovery-only. Scope (core, foundation or adjacent) refers to the collection boundary and is independent of editorial placement.

### Generation

- **Interactive Worlds.** Persistent state and rules concern world state and the consequences of actions. Game authoring and playability concern whether an authored program becomes a functioning playable world.
- **Code-Guided Visual Generation.** Executable video plans, proxy-conditioned rendering and appearance persistence each ask a different question. Geometry-indexed memory and revisit consistency concern appearance; a renderer may use executable inputs without owning state transitions.
- **Simulation.** Distinguish physical scene mechanisms, such as contact and joints, from scientific and engineering simulation, where domain-specific numerical validity is essential.
- **Scene & Asset Programs.** Focus on editable, composable and executable scenes or assets.
- **Learning from Executable Worlds.** Agent training environments and curricula concern learning through interaction. Program-derived supervision concerns the inputs, labels, rewards or distillation targets that a program supplies to learning.

### Understanding

- **World Reconstruction.** Inverse graphics recovers a scene reproducing observations; real-to-sim and system identification seek explanatory mechanisms and parameters. Interventions and extrapolation require separate evidence.
- **Executable Reasoning.** Running an explanatory program can support spatial, quantitative, predictive or counterfactual answers.
- **Rule Induction.** Recovering a transition rule from observations tests whether a program explains the observed changes.
- **Planning with World Models.** Using a modeled transition for search, control or decisions is a separate research objective.
- **Executable Verification.** Inspect executable checks, obligations and evidence that accept, reject or qualify world hypotheses.

The directions can form a loop through generation, execution, observation, verification and revision. Software execution, language, constraints and decoder components can be found through Discovery; only works that address a concrete selected research question enter a node.

## 2. Three topical entry points

**Benchmarks.** Assign a protocol to a research question by its input, required output and success criteria. A benchmark paper may define several protocols with different directions. The [Benchmark Atlas](benchmarks.md) retains the protocol identity, contract and boundary for the complete verified collection.

**Datasets.** Assign a specific dataset or subset based on substantiated task use, distinguishing designed purpose and later reuse. A public evaluation subset cannot establish access to a full training corpus. A paired dataset with potentially reversible signals needs actual task evidence to receive both directions.

Benchmarks and Datasets each organize selected objects under Generation and Understanding. A Cross-direction shortcut is computed as the intersection of their compound object keys (paper ID plus local ID). A work with two different objects in opposite directions has zero cross-direction objects unless an individual object belongs to both. Count protocols or datasets by these keys and report unique works separately.

**Surveys.** Organize surveys by each review's own framework, coverage and time range. Compare their terminology and stated scope. A technique discussed in a survey supplies evidence about that survey's perspective; implementation and adoption claims need evidence about the implementing work.

## 3. Technical distinctions for reading and searching

Use the optional comparison dimensions and associated object facts defined in [vocabularies](../data/vocabularies.yaml). The coarse dimensions cover roles of code, representations, dynamics, refinement, interaction, evaluation targets and domains. Missing detail does not prevent formal inclusion and broad labels cannot establish precise model-, stage- or component-level facts.

- Persistent program state and appearance memory require different evidence. Distinguish inspectable state from visual identity across revisits.
- Prescribed motion, engine-stepped dynamics and learned transitions differ in what owns future state. Interactive contracts differ from offline replay or program editing.
- A renderer realizes observations from a world representation or proxy. A decoder reconstructs observations from latents. A transition model determines future state.
- Streaming can describe generation, decoding or transport. On-demand world expansion is a separate mechanism. Latency and throughput apply to the measured stage, hardware, resolution and configuration.
- Several programs and parameter sets may explain the same observations. Extrapolation, intervention and identifiability are distinct claims.
- Executable, visual, physical and functional behaviour are different evaluation targets. Compare experimental groups and their actual results.

## 4. Editorial maintenance

Each curation node has a permanent ID, readable title, research question, boundary, and ordered direct members with reasons. A direct member identifies a work or one of its protocol or dataset objects. The build derives the descendant union, reverse index and counts. Membership in a child contributes to the parent; parents do not populate their children.

Preserve node IDs when moving or renaming a node. Add a node when a real reading need has emerged and its selection and exclusions can be explained from evidence. Keep representative reading order and reasons inside the relevant node. An editor may choose to leave well-verified papers outside the tree. A selected work's facts remain in its paper record, where they may be queried independently.

Paper PRs may append the proposed work or its exact object to existing nodes. Review tree changes and reordering separately. Authors can suggest placement and identify relevant evidence. Editors approve membership and reasons. Follow the [contribution guide](../CONTRIBUTING.md) for approval, extensions and development checks.
