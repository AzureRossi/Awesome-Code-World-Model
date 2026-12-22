---
name: query-papers
description: Find, compare and cite papers from the Discovery catalog and curated reading taxonomy.
---

## Inputs and outputs

Accept a research question, exact identity, filter expression or comparison request. Return matching permanent paper IDs, citations, evidence and coverage limitations. Read the [data guide](../../../docs/data-guide.md) for the data contracts, associated-fact queries and interpretation rules, and the [taxonomy](../../../docs/taxonomy.md) for curated reading topics and their boundaries.

## Workflow

For incremental updates, follow the JSON Feed from `index.json`, deduplicate by event ID and read the linked record for evidence. See [paper subscriptions](../../../docs/data-guide.md#paper-subscriptions) for gap recovery.

1. Follow the Agent guide and Data index links in the [generated repository README](../../../README.md) for this checkout's published catalog. Use its `llms.txt` and `index.json` for discovery. For exact identities, consult `identifiers.by_external` or `identifiers.by_id`. Follow each candidate's `detail_url` or load `papers.json` for recorded technical facts and abstracts. Retrieve the cited paper separately for full text. Use files from the same catalog build.
2. Treat local results as previews. Check publication provenance in the deployed index. In a trusted clone with Python dependencies and Node installed, query current YAML without rebuilding or editing any files. For a snapshot, use its own full records, vocabulary and curation index together. Discovery searches the full verified collection by default.

   ```bash
   uv run cwm query 'scope:core code:yes' --ids
   uv run cwm query 'track:benchmark secondary_track:dataset' --ids
   uv run cwm query 'any_track:dataset' --ids
   uv run cwm query --catalog dist/papers.json --vocabularies dist/vocabularies.json --curation dist/curation.json 'id:worldrender' --format bibtex
   uv run cwm query --help
   ```

   For a technical query with sparse coverage, show confirmed hits first. Separately identify candidates using broader filters and inspect primary sources. Never silently relax the user's constraints. If a local draft prevents validation, use the published snapshot and state its date.

   Use `--entity papers|benchmarks|datasets`, `--node ID`, `--direct`, `--format csv` or `--format bibtex` for reproducible selections. Use `--node` only when the research question explicitly requests a curated node. Use exactly one input source. Omit source options to read current YAML, or pipe `uv run cwm query-input` into `uv run cwm query --stdin`. For offline snapshots, provide `--catalog FILE`, `--vocabularies FILE` and `--curation FILE` from the same build. For compound queries, use the [query examples](../../../docs/data-guide.md#query-examples) and inspect actual linked objects in the matching records.
3. For benchmark comparisons, inspect the reported evaluation group, evidence and source labels. Use the comparison index if advertised and consult the [Benchmark Atlas](../../../docs/benchmarks.md) for protocol boundaries.
4. If a query fails, check the syntax and current vocabulary and consult the CLI help or browser filter options. For an unavailable index, use complete published records or a local build. Report missing modules and inaccessible evidence as limits on the result.
5. Cite original sources and preferred publications according to the data guide; include exact object IDs, requested curated memberships if applicable, and reviewed or partially checked coverage counts with the catalog denominator. Distinguish indexed resource links from documented release facts. Consult published `news.json` for public updates, or its sole source `data/news.yaml` in a local clone.

## Completion

Return a deduplicated selection, the exact query or filters used, source-backed claims and coverage limits. A zero-match result requires a coverage explanation. Provide export output when requested.
