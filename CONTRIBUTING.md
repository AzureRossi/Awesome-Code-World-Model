# Contributing

We welcome papers, official projects, classification corrections and missing earlier work. The collection focuses on executable representations of worlds, with a separately labeled boundary for software execution models and alternative representations.

## Add a record

1. Provide a primary source: arXiv, publisher, official technical report or author-maintained project.
2. Check the exact title, authors and first submission date. Leave publication date null if unconfirmed. Do not infer a release date from repository creation.
3. Choose the primary research question in `data/taxonomy.json` that best fits the main contribution. Add a cross-category only when the work substantively answers that question too; cross-listed works appear in both README sections. Explain the role of code and who determines the next state.
4. Add a unique record to `data/papers/<id>.yaml` using `schema/paper.schema.json`. Preserve the source abstract separately from the editorial summary. Each resource needs its own type and provenance URL.
5. Set `verification.basis` honestly: primary abstract, official project, or full text. Record the date on which you reviewed the source.
6. Set `classic: false` and an empty `classic_note` by default. Selecting a representative work requires an editorial rationale. Set `resources_checked` to the resource review date and record any caveats in `resources_note`. Resource badges and evidence are derived from non-paper links.
7. Set `collections` and `benchmarks` (empty arrays when not applicable). A named benchmark protocol records `name`, `input`, `artifact`, `checks`, `caveat` and a primary `source`. Benchmark names within method papers are aliases, not additional paper records. Set `benchmark_paper: true` only when the benchmark itself is the primary contribution; such papers are also listed in the README benchmark section. Likewise set `dataset_paper: true` (with `d_corpora`) only when a reusable dataset or corpus is the primary contribution; evaluation-only datasets count as benchmarks. Keep collection membership aligned with the protocol and identify differences between paper and public-release versions.
8. After human review, set `verification.status: verified`. Automated issue drafts must stay `draft` until reviewed.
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

Generated files (README, Benchmark Atlas and dist/) are maintained by the build. Submit source changes; the publish workflow regenerates the documents and deploys dist/. Use templates/ for generated page layouts and site/app.js, site/style.css, site/home.css and site/identity.css for frontend changes. See [docs/FRONTEND.md](docs/FRONTEND.md).

Add collection announcements to data/news.json. Categories list representative works first and then other papers by first submission date, including cross-listed contributions.

## Submit through an issue

Use the paper form and supply the primary source, contribution types, code role and available resource URLs. A maintainer can label an arXiv submission to-pr to prepare a draft PR. The draft requires human review even when an optional model has checked sources.

## Discover or audit candidates

Run python scripts/discover.py --days 14 locally to produce candidate JSON, or python scripts/audit.py for link and overdue-code checks. Read primary sources and apply the review checklist before adding or editing records.

## Review checklist

- Is code the world representation, a controller, a rendering condition, or the object being predicted?
- Is this generated motion, an engine-stepped physical simulation, or a learned transition?
- Do tags describe measured targets rather than imply success?
- Are streaming, throughput and interaction latency distinguished?
- Is the main contribution generation or understanding, with useful cross-links?
- Are code links distinguished from project, data and weight links?

原始分类理由可以使用中文。代码注释和维护提交默认使用中文。英文主目录面向国际读者；中文深度分类说明在 `docs/TAXONOMY.md`。
