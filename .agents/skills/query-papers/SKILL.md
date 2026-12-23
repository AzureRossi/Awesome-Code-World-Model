---
name: query-papers
description: Find, compare and cite papers from the Paper Index and research taxonomy.
---

## Inputs and outputs

Accept a research question, exact identity, filter expression or comparison request. Return matching permanent paper IDs, citations, evidence and coverage limitations. Read [field definitions](../../../src/cwm/schema/) for fact semantics, and the [topic definitions](../../../data/taxonomy/) for research topics and their boundaries.

## Workflow

Use the JSON Feed for new papers and announced events. Deduplicate by event ID. Ordinary corrections need not create events. For complete synchronization, compare full records from `papers.json` by permanent ID against the previous snapshot.

1. Follow the Agent guide and Data index links in the [generated repository README](../../../README.md) for this checkout's published catalog. Use its `llms.txt` and `index.json` to search the Paper Index. For exact identities, consult `identifiers.by_external` or `identifiers.by_id`. Follow each candidate's `detail_url` or load `papers.json` for recorded technical facts and abstracts. Retrieve the cited paper separately for full text. Use files from the same catalog build.
2. Treat local results as previews. Check publication provenance in the deployed index. In a trusted clone with Python dependencies and Node installed, query current YAML without rebuilding or editing any files. For a snapshot, use its own full records, vocabulary and curation index together. The Paper Index searches the full collection by default.

   ```bash
   uv run cwm query 'code.linked == True' --ids
   uv run cwm query 'track.primary == "benchmark" and "dataset" in track.secondary' --ids
   uv run cwm query '"dataset" in track.any' --ids
   uv run cwm query --catalog dist/papers.json --vocabularies dist/vocabularies.json --curation dist/curation.json 'id == "worldrender"' --format bibtex
   uv run cwm query --help
   ```

   For a technical query with sparse coverage, show confirmed hits first. Separately identify candidates using broader filters and inspect primary sources. Never silently relax the user's constraints. If a local draft prevents validation, use the published snapshot and state its date.

   Use `--entity papers|benchmarks|datasets`, `--node ID`, `--direct`, `--format csv` or `--format bibtex` for reproducible selections. Use `--node` only for a requested topic. It scopes object queries to the selected protocols or datasets. A paper-level `taxonomy_nodes` match alone does not bind an object. Use exactly one input source. Omit source options to read current YAML, or pipe `uv run cwm query-input` into `uv run cwm query --stdin`. For offline snapshots, provide `--catalog FILE`, `--vocabularies FILE` and `--curation FILE` from the same build. For compound queries, use `any(... for x in collection)` to bind multiple facts to one object and inspect actual linked objects in the matching records. Browser Filters generate predicates on supported categorical, boolean and range fields from the same field catalog; multiple choices on a single field are alternatives, and choices across fields of one collection bind to the same row. A retained Query expression is conjoined separately with facet predicates, so combine it in the Query Bar if conditions must bind to the very same object. Inspect the generated query and object labels in Customize, Table, Compare or Detail for the exact context.
3. For benchmark comparisons, inspect the reported evaluation group, evidence and source labels. Use the comparison index if advertised and inspect the protocol input, artifact, checks and caveat in the defining record. A protocol definition alone does not establish experimental use.
4. If a query fails, check the syntax and current vocabulary and consult the CLI help or browser filter options. For an unavailable index, use complete published records or a local build. Report missing modules and inaccessible evidence as limits on the result.
5. Cite primary sources and the preferred publication, then include exact object IDs, requested topic memberships if applicable, and reviewed or partially checked coverage counts with the catalog denominator. Distinguish indexed resource links from documented release facts. Consult published `news.json` for public updates, or its sole source `data/news.yaml` in a local clone.

## Completion

Return a deduplicated selection, the exact query or filters used, source-backed claims and coverage limits. A zero-match result requires a coverage explanation. Provide export output when requested.


## Query semantics

Read `fields.json` for paths, operators, collection bindings and units. Use `vocabularies.json` for canonical IDs, labels, definitions, exclusions, aliases, strict parent relations and missing states. Use `schema.json` to verify source structure. For example:

```bash
uv run cwm query '"SIMPLER" in evaluated_benchmarks' --ids
uv run cwm query 'missing(track)' --ids
uv run cwm query --entity datasets '"worldrender/dataset/dataset-worldrender-main-training-dataset" in objects' --ids
uv run cwm query '"world model" in author_text' --ids
uv run cwm query 'any(u.access == "public" for u in training_data_uses)' --ids
uv run cwm query 'any(m.causal == True and m.streaming == True for m in technical_details.models)' --ids
uv run cwm query 'any("explicit_state" in w.representation and "learned" in w.dynamics and w.writeback == "none" for w in technical_details.world_states)' --ids
uv run cwm query 'any(c.signal == "depth" and c.timing == "online" for c in technical_details.conditioning)' --ids
uv run cwm query 'any(o.observer == "policy" and o.access == "partial" for o in world_observability)' --ids
uv run cwm query --entity benchmarks --format csv
```

For paper queries using any(), JSON results include matched_facts with the bound collection, object ID where available, and relation context. Full results include rows and evidence. Only true conditions match. Unrecorded facts and explicit uncertainty stay undetermined under comparisons with concrete values, including negation. Query explicit missing terms by their ID; membership resolves aliases and includes strict descendants. Explicit null differs from omission. Bind related predicates inside one `any(... for x in collection)`. Independent conditions may match different objects. For nested recorded objects, use the derived `dataset_releases`, `dataset_scales`, `training_data_uses`, `training_model_updates`, `world_observability`, `world_persistence`, `world_feedback` and `evaluation_comparisons` collections. Nested quantifiers and chained comparisons are unsupported. Actual evaluations require `role: used`; actual training inputs come from stage uses, including exact subset bindings. Reference names ignore case, spacing and dash variants. An unversioned name in a list can match a versioned entry. Specify the version for exact matching. Name matches do not establish entity identity.
