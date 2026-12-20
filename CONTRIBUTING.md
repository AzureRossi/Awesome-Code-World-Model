# Contributing

We welcome papers, official projects, classification corrections and missing earlier work. The collection aims to cover code world models and proxy-conditioned world models comprehensively. Adjacent work is selected for its relevance to core research questions and technical comparisons.

## Add a record

1. Provide a primary source: arXiv, publisher, official technical report or author-maintained project.
2. Check the stable identifiers, exact title, authors and first submission date. Treat a normalized title match as a possible duplicate for review. Leave publication date null if unconfirmed. Repository creation and paper publication have different date meanings.
3. Choose the primary research question in `data/taxonomy.json` that best fits the main contribution. Add a cross-category only when the work substantively answers that question too; cross-listed works appear in both README sections. Explain the role of code and who determines the next state.
4. Add a unique record to `data/papers/<id>.yaml` using `schema/paper.schema.json`. Preserve the source abstract separately from the editorial summary. Each resource needs its own type and provenance URL.
5. Set `verification.basis` honestly: primary abstract, official project, or full text. Record the date on which you reviewed the source.
6. Set `classic: false` and an empty `classic_note` by default. Selecting a representative work requires an editorial rationale. Set `resources_checked` to the resource review date and record any caveats in `resources_note`. Resource badges and evidence are derived from non-paper links.
7. Set `collections` and `benchmarks` (empty arrays when not applicable). A named benchmark protocol records `name`, `input`, `artifact`, `checks`, `caveat` and a primary `source`. Benchmark names within method papers are aliases, not additional paper records. Set `benchmark_paper: true` only when the benchmark itself is the primary contribution; such papers are also listed in the README benchmark section. Likewise set `dataset_paper: true` (with `d_corpora`) only when a reusable dataset or corpus is the primary contribution; evaluation-only datasets count as benchmarks. Keep collection membership aligned with the protocol and identify differences between paper and public-release versions.
8. After human review of the core facts, a record can become `verification.status: verified`. Automated proposals remain `draft`. Add technical modules as evidence becomes available and record their review scope separately under `module_coverage`. Preserve already verified facts during draft updates.
9. Install the dependencies, validate the data and run the tests:

   ```bash
   pip install -r requirements.txt -r requirements-dev.txt -r requirements-agent.txt
   python -m playwright install chromium
   python scripts/build.py --check-data
   python scripts/build.py --out dist
   pytest -v
   node --check site/app.js
   node --test tests/home.test.cjs
   ```

Generated files (README, Benchmark Atlas and dist/) are maintained by the build. Submit source changes; the publish workflow regenerates the documents and deploys dist/. Use templates/ for generated page layouts and site/app.js, site/style.css and site/home.css for frontend changes. See [docs/FRONTEND.md](docs/FRONTEND.md).

Add collection announcements to data/news.json. Categories list representative works first and then other papers by first submission date, including cross-listed contributions.

## Submit through an issue

The paper form requires a primary source. TL;DR, official resource links, corrections and experiment locations are optional. A maintainer can apply the `to-pr` label to an arXiv submission to prepare a draft PR with evidence and a review checklist. A submission without usable arXiv metadata or one proposing changes to an existing paper goes into manual review. A missing model or unavailable full text leaves a bibliography draft and its review checklist.

## Technical evidence

Select the modules applicable to the paper. Record evidence URLs, locations and check dates. Follow `schema/paper.schema.json` for shapes and `data/taxonomy.json` for vocabulary definitions. Incomplete technical modules are optional at publication time.

- Use stable local IDs for model, dataset, proxy and resource references. Attach conditions to the actual model, role and stage. Attach training datasets to their actual training stage.
- Record each component or data subset release with its own scope, access and evidence. Keep publication and current link reachability separate.
- Keep evaluation suites, tasks and comparisons in the same experiment group. Preserve source method labels, variants and the original table reference.
- Leave uncollected technical fields absent. Use documented missing states and source-backed explicit negatives. The [review prompt](scripts/prompts/classify.md) defines additional examples for optional modules.

## Discover or audit candidates

Run python scripts/discover.py --days 14 locally to produce candidate JSON, or python scripts/audit.py for link and overdue-code checks. Read primary sources and apply the review checklist before adding or editing records.

## Review checklist

- Is code the world representation, a controller, a rendering condition, or the object being predicted?
- Is this generated motion, an engine-stepped physical simulation, or a learned transition?
- Do tags describe measured targets rather than imply success?
- Are streaming, throughput and interaction latency distinguished?
- Is the main contribution generation or understanding, with useful cross-links?
- Are code links distinguished from project, data and weight links?

Maintain published records, labels and public-facing documentation in English.
