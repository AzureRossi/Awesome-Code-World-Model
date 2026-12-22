# Data guide

Use this guide to select, interpret, query and cite the catalog's research data. The [taxonomy guide](taxonomy.md) explains curated reading questions. The [vocabularies](../data/vocabularies.yaml) define controlled terms, aliases and strict parent relationships. The [curation files](../data/taxonomy) hold editorial node choices. The [schema root](../schema/paper.schema.yaml) and [schema modules](../schema/) define record structure and constraints. The build publishes the self-contained JSON Schema as `schema.json`.

## Collection boundaries

The collection covers executable world construction, inference of world mechanisms and code-derived conditions for generative world models.

- Include code as an inspectable world representation, executable explanation, simulator, controllable rendering proxy or source of verified supervision and evaluation.
- Include inverse graphics, system identification and executable verification when reconstructing or explaining worlds is the research objective.
- Select foundations, surveys, alternative representations, decoders and software execution worlds for relevant technical contrasts or research lineage. Ordinary programming, control-policy generation and general-purpose video or 3D generation require a substantive connection to the research scope.

## Verification scope

Source records retain provenance, basis and inspection date. Approval belongs to the protected PR history. Check the catalog-level `publication` value in the published index or bulk JSON. Local output is a preview.

Curators check primary metadata, abstracts, official project materials and selected full-text sections. Each record documents its verification basis, date and source. Verification does not imply independent reproduction of results. A null first-public date remains unresolved.

## Data organization

Each work has one source record at `data/papers/<id>.yaml`. The permanent ID also identifies the published record. All verified works appear in Discovery. Editorial selection and ordering belong in the curation files; a work may be present in multiple reading nodes or in none. The [Benchmark Atlas](benchmarks.md), README, website and machine-readable files are generated from these sources. Public updates come from [news.yaml](../data/news.yaml).

The editorial `summary` and the original `abstract` serve different purposes. Preserve the abstract verbatim. Use `track` to classify the work by its principal output. Use `contributions` for optional author-supplied or paper-derived highlights in presentation order. Prefer one to five items of one or two sentences each. Preserve the authors’ meaning, avoid unsupported superiority claims and omit highlights when the evidence is unclear.

```yaml
contributions:
  - Introduce a video-to-code evaluation protocol.
  - Create paired simulations and videos for evaluation.

track:
  primary: benchmark
  secondary: [dataset]
```

Choose exactly one primary track when supported. Omit the entire field when unresolved. Choose the central claim in the title, abstract and introduction to break ties. Additional distinct outputs go in the optional `secondary` list. A dataset or benchmark used in experiments does not by itself qualify.

| Track | Principal output |
| --- | --- |
| `method` | A model, algorithm or training technique |
| `system` | An integrated platform, engine or toolchain |
| `benchmark` | An evaluation task, protocol or suite |
| `dataset` | A corpus or data resource |
| `analysis` | A theoretical result or empirical finding |
| `survey` | A synthesis of prior work or a research agenda |

Use `track:dataset` for primary matches, `secondary_track:dataset` for additional outputs, `any_track:dataset` for either and `track:missing` for unclassified works. Highlights are searchable as text. Track selection is independent of direction and curated reading membership.

Protocol definitions, actual evaluation use and dataset contributions are distinct. Named protocols, datasets, released subsets and model variants have persistent local identities inside their paper record.

Use YAML 1.2 with unique string keys, no explicit tags, anchors or aliases, and lowercase `true` and `false` for booleans. Quote strings that resemble dates, numbers, nulls or booleans. For example, `012` is the integer 12, `1e3` is a float and `'012'` preserves the identifier. A bare calendar date is read as a date and normalized to ISO text for publication.

Paper YAML files use consistent field order and indentation with the long abstract last. Run `uv run cwm format --check` for a read-only format check and `--write` to format records. The build derives fields such as `resource_status`, index counts, resource kinds, links, community snapshots, node membership and reverse indexes. Read the schema as the contract for source records and the published detail or bulk record for the build-enriched facts.

## Work identity and publication history

Permanent IDs and filenames survive title corrections and subsequent publications. A substantively distinct follow-up receives its own record. Canonical arXiv, DOI and OpenReview identities are checked across every known publication and external alias. Titles, authors and project URLs only identify possible duplicates for review. New slugs also avoid collisions between BibTeX citation keys. DOI matching is case-insensitive, OpenReview IDs preserve case, and arXiv versions resolve to their base identity.

The ordered `publications` array puts the preferred citation first and retains earlier preprint, conference, journal, workshop or report versions. Record arXiv, DOI and OpenReview identifiers on their corresponding publications. An OpenReview identifier identifies a review platform record; conference acceptance requires separate evidence. Work-level `identifiers` hold established aliases without an associated publication. Register each canonical identifier once. Keep base arXiv identities and record the actual version separately when it matters. If a publication differs in title or authors, record its overrides; the work-level bibliography supplies defaults. Non-publication projects omit `publications`.

The work-level `published` records the first public date with its `date_basis`. Each publication can have a `date`, `updated` version date, and citation or volume `year`. The work's `added` records catalog intake. Repository creation and all of these dates represent different events. A later formal publication leaves the original timeline position intact. An unconfirmed first public date remains null.

For example, a work can contain the following publication history, using only independently established values:

```yaml
publications:
  - type: conference
    venue: Example Conference
    year: 2025
    doi: 10.1234/example
  - type: preprint
    date: '2024-10-01'
    updated: '2025-01-01'
    arxiv: '2410.00001'
published: '2024-10-01'
date_basis: arxiv_first_submission
```

## Evidence levels for resources and claims

Verify exact titles, authors, stable identifiers, contribution, dates and resource provenance against primary sources (arXiv, publishers, official project pages, technical reports and author-maintained repositories or cards).

- `primary_metadata` records inspection of primary bibliography before the abstract or full-text review scope is established.
- `primary_abstract` records abstract-level review of identity, metadata and contribution.
- `official_project` records review of official project material, technical reports or repository documentation.
- `full_text` records inspection of relevant full-text sections.

The verification basis and check date describe actual review. A human-reviewed identity, source, first-public-date basis, factual summary, collection scope and verification suffice for formal inclusion. A reading position and optional technical fields are independent of admission. Every automated proposal remains a draft until a human approves the core facts; preserve existing verified facts while proposed updates await review. Optional modules can be added incrementally using source URLs, specific locations (sections, tables, source files or card headings), dates and scope. Critical release and comparison facts require direct source locations. Independent reproduction is a separate activity.

Performance results are author-reported unless independent evidence is recorded. For example, [StreamRender-H3](https://nvlabs.github.io/Sana/Sol-Engine/StreamRender-H3/) reports a rendering step. Compare stage, hardware, resolution and configuration before interpreting latency and throughput.

### Author statements

An author may clarify a missing fact in a public issue or PR. A maintainer can preserve the attributed clarification in `author_statements[]` after checking the speaker's connection to the work, the scope and the permanent source link. Record `kind: author_statement`, `speaker`, `scope`, `claim` and `evidence` with the public permalink, location and check date. The check verifies attribution. These statements appear separately in details and JSON. They support attributed wording searches, separate from release badges, technical filters and reviewed module coverage. Keep unconfirmed authorship, private messages and disputed material out of the catalog. Add an independently corroborated fact to its actual module with its own sources.

## Missing values and module coverage

| State | Interpretation |
| --- | --- |
| Absent field | Information has not been collected or recorded. |
| `unknown` | Relevant material was checked but the value remains uncertain. |
| `not_reported` | Checked relevant sources omit the detail. |
| `not_applicable` | The fact is outside the documented scope. |
| `null` | An unresolved value where the schema permits null (for example an unconfirmed date). |
| `false` | A confirmed negative for a boolean fact, supported by evidence. |
| Empty list | An explicitly empty set of applicable facts, where supported by the schema. |

Use only missing states allowed by the schema for the field. Inaccessible material may leave information absent or explicitly unknown after review. Open technical vocabularies permit `other` with the original term, rationale and evidence. Vocabulary aliases resolve domain terminology to canonical terms. Strict parent relationships allow a parent query to include documented descendants (for example distillation includes step distillation).

Record-level verification and `module_coverage` are independent. Coverage uses `not_checked`, `partial`, `reviewed` and `not_applicable` with review scope and evidence. Missing coverage is unrecorded. A reviewed module covers its documented scope, which may still contain unknown or unreported values. Independent approval covers the explicitly listed module scopes in the final proposal. Changes to covered source facts or their local dependencies require renewed review. See [module confirmation](../CONTRIBUTING.md#confirm-technical-modules) and the [incremental workflow](../CONTRIBUTING.md#incremental-technical-facts). The public index and bulk catalog report coverage counts, including unrecorded records. Report the reviewed and partially checked counts and the catalog denominator for coverage-limited results, including zero matches. Absence from a query result alone supplies no evidence of a negative technical fact.

## Associated technical facts

Models, worlds, proxies, components, datasets, benchmarks, resources and training stages have paper-local IDs. Interpret facts through their object references.

- Bind conditioning to the actual target model, input role and stage. Training inputs, generation targets and evaluation evidence serve distinct roles. `conditioning.required` requires explicit evidence that the signal is mandatory for that target and stage. Support alone leaves the requirement unresolved.
- Record named model variants in `models`. `model_overview` describes base-model, training-method or delivery facts that apply at work level and cannot be attributed to named variants. Record delivery in `model_overview.delivery` or a named model’s `delivery`, with actual acceleration methods in `inference_acceleration`.
- Bind training data to the stages that use them. Dataset purpose describes usage context. Stage references describe actual data use. A stage-level public/private mixture requires evidence of both within that stage.
- Dataset measures carry units, scope and bounds. Unstructured scale descriptions belong in `scale_note`; quantitative measures belong in `scale`. Training ratios carry their sampling basis. Complete distributions with a common basis are checked against a sum of one.
- Evaluation groups bind suite and version, task, split, source table and original comparison label. Keep method variants and comparison context together. Distinguish external experimental comparisons, ablations, citations and dependencies. Preserve original labels and evidence for unmatched methods. An explicit `protocol: {paper, benchmark}` or `dataset_refs: [{paper, dataset}]` binds a verified cross-work object reference. Suite names support text lookup independently of object identity.
- Record only forward, evidence-backed citations and dependencies. For references, use documented external identifiers when available. Leave resolved catalog target IDs and reverse relations to the build, which resolves external identities across publication history. A name alone cannot establish a target ID.

## Resource and release semantics

Register each additional external resource once in `resources` with a stable local `id`, `kind`, URL and provenance. Resource kinds are `paper`, `project`, `code`, `hf_paper`, `weights`, `data`, `demo`, `blog` and `docs`. The build derives paper links from publication identifiers. Use a publication's `source` for a primary publication link that cannot be derived, or its `resource` reference if the resource is registered. Resources can be omitted when no additional URLs are recorded.

`code:yes`, `data:yes` and `weights:yes` indicate indexed resource links. Project pages, demos and Hugging Face Paper pages have their own kinds. A project link, resource URL or repository existence alone cannot establish artifact availability, authorship, license or runnable code. `public_data:yes` indicates at least one documented public dataset. A public evaluation subset cannot establish access to a training corpus.

Release facts belong to the specific component, checkpoint or dataset subset. Code components can have independent release status before a repository exists. Dataset items have stable IDs, can point to a parent dataset and refer to registered resources by ID. Dataset `coverage: partial` describes incomplete dataset release; whole-dataset access may remain uncollected. Use dataset release entries for documented subset-specific access and plans. Historical release, coverage (full or partial), access, license, remaining release plans and current link reachability are independent. Record release plans for unreleased or partially released materials. Explicit release announcements and refusals require direct evidence. A null release flag means checked but undetermined; an absent flag means uncollected. A reachable link can point to gated or restricted material. A failed URL check leaves the historical release claim intact pending review. Verified download filters require dated reachable official release links and documented access; they do not establish successful downloads or execution.

Community sorting uses dated source snapshots. Official code repository roles establish the official star-ranking basis. When official roles are unavailable, a labeled associated-repository basis reflects the largest indexed associated repository count. GitHub stars and Hugging Face upvotes are refreshed independently of the paper YAML. Daily ranks require a verified ranking feed and date before publication. Unknown counts remain absent.

## Paper subscriptions

The website advertises RSS 2.0 (`feed.xml`) and JSON Feed 1.1 (`feed.json`). Both contain the same latest 100 paper events. See `index.json` under `feeds`. Deduplicate by event ID, including events sharing a date. Dates use midnight UTC for day precision. The current paper snapshot may change without a new event.

An approved paper's `added` date places its first entry. The original publication date stays in `_cwm.published`. JSON clients can use `_cwm.paper`, `_cwm.event`, `_cwm.change` and the absolute `_cwm.detail_url`. Recover older additions from `papers.json` and older explicit changes from `news.json`. A first subscription can mark the current IDs as seen.

After an important update is verified, a maintainer can add an `event` mapping to a normal [news entry](../data/news.yaml). Use a unique immutable slug for each occurrence. The news date is the date the change was confirmed. For example:

```yaml
event: {id: example-training-release, paper: example, type: code_released}
```

Supported update types are `publication_updated`, `code_released`, `dataset_released`, `weights_released` and `research_updated`. Confirm the referenced paper and release evidence before publishing. General announcements, formatting edits and popularity snapshots generate no events.

## Data interfaces

Find the published site via the [README](../README.md) or build locally using the [contribution guide](../CONTRIBUTING.md#development-and-tests). The paths below are relative to the website root (or local `dist/`).

| Interface | Use |
| --- | --- |
| `llms.txt` | Quick entry point for external agents and links to data and guides. |
| `index.json` | Compact discovery index with stable paper and object IDs, bibliography, resource indicators and optional technical metadata. Follow each `detail_url` for complete facts. |
| `papers/<id>.json` | Detail envelope with source, page and detail URLs, and a `paper` object identical to the corresponding bulk record. |
| `papers.json` | Full catalog for offline analysis, abstract and associated-fact queries (paper full texts are not included). The index omits abstracts and complete technical facts. |
| `vocabularies.json`, `schema.json` | Controlled terms and source-record JSON Schema. Use files from the same build or downloaded snapshot when combining data. |
| `curation.json` | Derived curated nodes, direct members, descendant unions, reverse references, unique counts and per-object cross-direction intersections. |
| `news.json` | Structured public collection and library updates. |
| `comparisons.json` | Experimental comparison index, when advertised by `index.json.comparison_index`. |
| `benchmarks.html` | Human-readable Benchmark Atlas, also available in [Markdown](benchmarks.md). |

The index exposes `identifiers.by_external` (canonical namespaced key to permanent ID), `identifiers.by_id` (permanent ID to external aliases), and `objects.benchmarks` / `objects.datasets` (stable compound keys with detail and static URLs). Both local `evaluations.datasets` and exact `evaluations.dataset_refs` and `evaluations.protocol` references contribute deduplicated `evaluated_by` rows (`proposed_by` for explicitly proposed protocols). Rows retain the reported evaluation context, role, bindings and evidence. `benchmark_usage` is a separate lookup by reported suite name. It distinguishes explicit proposals from evaluation contexts. Name matches do not establish protocol identity.

Comparison index entries retain suite, version, task, split, source ID, label and evidence. `by_target`, `by_reference` and `by_suite` map internal IDs, canonical aliases and suite names respectively to comparison entry positions. `target_id` is resolved by exact identity when possible. Unindexed references remain available for future resolution. Ablations do not populate these external-comparison lookup maps. Documented citations and dependencies appear separately under `index.json.relations` when recorded.

For browser and CLI JSON selections, `papers` is the selected subset. `catalog_count` and `module_coverage` retain the complete catalog denominator and module state counts, and `curated_at` records the snapshot date. CLI query results include `searched_count` for queries over exported subsets. Benchmark or dataset selections include `objects`, keyed by paper, type and local ID; `count` reports selected entities and `paper_count` reports their unique works. Linked data resources lacking a recorded dataset object remain separate from the dataset count; the CLI reports these through `linked_resources`, `linked_resource_papers` and the inclusive `matched_paper_count`. Author-term results include `author_matches`, identifying the text and source that matched. Evaluation-bound object selections include the matched evaluating paper ID and full evaluation context, including evidence, in JSON and the CSV `evaluations` column. Dataset access predicates apply to the selected referenced dataset. Paper CSV includes a JSON `record` column with the complete selected record. JSON and CSV export matching objects; BibTeX exports their distinct works. When community snapshots are unavailable, `sort_notice` reports the date-order fallback. Use a published community-signal snapshot for popularity comparisons.

## Query examples

With no source option, `cwm query` validates current YAML. Use `--stdin` for a `cwm query-input` stream, or `--catalog FILE` for a snapshot. Only snapshot mode accepts `--vocabularies` and `--curation`. By default it reads the adjacent vocabulary and embedded curation.

The browser and `cwm query` share the query engine (`query.select` returns matched papers, objects and evaluation members). Export formatting uses a shared module independently of browser presentation. Pure fact queries search all verified works by default, including those outside curation. In a trusted clone with the dependencies installed, query the current catalog without writing build outputs:

```bash
uv run cwm query 'code:yes data:yes' --ids
uv run cwm query 'public_data:yes' --format csv
uv run cwm query 'id:worldrender' --format bibtex
uv run cwm query --entity datasets --node generation-paired-data --ids
uv run cwm query --entity datasets 'object:worldrender/dataset/dataset-worldrender-main-training-dataset' --ids
```

Search by title, author, date, optional dimensions or author wording (`author_term:"phrase"`). Exact identities accept `id:SLUG`, `arxiv:ID`, `doi:DOI`, `openreview:ID` or standard identifier URLs. Different fields intersect. Duplicate singleton fields are errors; use numbered component groups for independent components. Use the same query text in the browser's search field. Use `node:ID` for an exact curated node scope including descendants or `node_direct:ID` for direct members. The node scope can be removed independently of fact filters. `object:PAPER/dataset/ID` or `object:PAPER/benchmark/ID` selects an exact object, and `cross_direction:datasets` or `cross_direction:benchmarks` selects the derived same-object intersection. The associated-fact examples below are valid predicates; matches depend on recorded technical facts and may be empty in the current catalog.

| Query | Association being checked |
| --- | --- |
| `world_dynamics:script world_interaction:closed_loop` | One world with both dynamics and interaction attributes. |
| `condition_signal:depth condition_role:input condition_stage:inference condition_required:yes model_role:renderer` | A mandatory depth input in inference for a renderer. Omitting the required filter also allows documented optional input families. |
| `delivery:streaming` | Documented streaming delivery at the work or model level; the delivery vocabulary includes more specific streaming modes. |
| `delivery:missing` | No delivery metadata recorded. |
| `training_access:mixed` | Public and private data used within one training stage. |
| `dataset_coverage:partial` | Documented incomplete dataset release. |
| `dataset_access:public dataset_purpose:training` | One dataset with both access and purpose recorded. |
| `dataset_release_purpose:training dataset_download:public component_kind:inference component_download:public` | Public training data release and public inference component release, each checked in its own object. |
| `component_kind:inference component_release:released component2_kind:training component2_release:not_released` | Evidence for both a released inference component and a separate explicitly unreleased training component. |
| `author_term:"world model"` | Original title, abstract or attributed public author statement contains the term; inspect the matching text source. |
| `evaluation_role:used evaluation_data:public` | A reported used evaluation context with an explicitly referenced public dataset. |
| `evaluation_suite:"WorldRender appearance-memory benchmark" comparison:2610.28630` | Reported comparison within the named experimental context. |
| `comparison:label:SolarRenderer` | Original method label when searching reported comparisons. |

Cite the preferred publication when available and the original primary resource or `verification.source` with its `verification.basis` otherwise. Cite a technical fact using its evidence URL and location, or its resource provenance, with the recorded review date. Include the coverage denominator, explicit node scope if requested and other scope limits. Deduplicate selections by permanent paper ID. Export the exact selection through the browser or CLI.

## Further reading

- [Awesome Interactive World Model](https://github.com/EasonTuT/Awesome-Interactive-World-Model)
- [arXiv API user manual](https://info.arxiv.org/help/api/user-manual.html)
- [Code Video Model technical report](https://code-video-model.github.io/tech_report.pdf)
- [Contributor and maintenance workflows](../CONTRIBUTING.md)
