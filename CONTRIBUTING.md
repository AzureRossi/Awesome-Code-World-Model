# Contributing

## Repository identity

[AzureRossi/Awesome-Code-World-Model](https://github.com/AzureRossi/Awesome-Code-World-Model) is the original upstream project and the source of the collection citation. A fork can publish its own catalog and receive submissions. The site build uses `--repository owner/name`, then `GITHUB_REPOSITORY`, then the local GitHub origin, falling back to upstream for a source archive. Its navigation, issue and skills links target the deployment repository, while project attribution and stars link to upstream. The [collection metadata](data/collection.yaml) supplies the shared description and citation. The citation URL comes from the upstream repository.

## Submit with your agent

Give the [add-paper skill](.agents/skills/add-paper/SKILL.md) one primary link. Confirm the proposed facts, sources, open questions and optional reading suggestions. Submit the reviewed diff from your fork. Use a draft PR for incomplete records. A complete proposal can start ready for review. Corrections preserve the permanent ID, first publication and existing evidence.

## Submit through an issue

[Suggest one link](.github/ISSUE_TEMPLATE/quick.yml). A human with write access applies `to-pr` to authorize intake. arXiv metadata can seed a draft without a model. Other sources can require model access or manual investigation. Automated intake accepts a complete validated proposal. Pydantic AI can request one correction within the original usage limits. Unresolved errors require manual follow-up. No invalid patch is silently trimmed to fit. The workflow rechecks the live label, permissions and main revision. Both automated entry points check open PRs for matching paths and publication identifiers before creating a fresh one-file branch. If branch creation succeeds but opening the PR fails, inspect the branch and open the missing PR manually. Existing refs are never overwritten. Use only public information.

<div id="add-a-record"></div>
<div id="technical-evidence"></div>

## Automatic review and human approval

1. All three sources (author PR, Quick Issue and maintenance) use the same CI and independent review. The trusted reviewer reads bounded data blobs, fetches sources independently and updates one comment for the head and base. Automated proposals contain one paper. In a multi-paper PR, every paper needs its own inspected primary citation, including paper ID, URL and location. A maintainer may request `/review`. The GitHub App publishes a fresh `cwm/research` Check Run bound to the head, PR and trusted base. The comment is informational.
2. Fix errors and mark a complete PR ready. For optional reading suggestions use the **Taxonomy** section of the PR description with stable node IDs and evidence. The reviewer can agree, disagree or propose a strong additional match. Apply accepted edits to the same PR before final approval. A suggestion alone never edits a file or blocks inclusion.
3. An independent maintainer checks primary evidence, the module list and the final diff, then selects **Approve** after the current research check completes. A configured owner or maintainer needs live write permission. The PR author and original issue author are excluded. A changed revision needs fresh review. Disabled, incomplete or unsupported research blocks paper approval. A manual report cannot satisfy the App check. Draft PRs wait for readiness. Ordinary discussion does not consume the hourly research quota.
4. The App rechecks live approvals and the App check, then can enable native squash auto-merge. GitHub enforces required checks. A draft cannot pass the paper gate. Unrelated engineering edits, file removals or tree restructuring require separate human handling.

### Confirm technical modules

Use `partial` with scope and evidence for newly examined modules. A maintainer can request a change to `reviewed` on the proposal before final review. The summary lists each requested confirmation. Approve only after independently checking each scope. Otherwise change it back to partial. An unchanged reviewed module cannot carry over when its underlying facts change. Renew its evidence or mark it partial. No bot writes approval into the paper.

### Independent manual research review

Follow [review-paper](.agents/skills/review-paper/SKILL.md) in a fresh trusted session. Never install or execute PR code with secrets. Reconstruct the work from primary sources, report limitations and resolve substantive disagreements before approving.

## Submit and review a paper record

Propose one primary [track](docs/data-guide.md) when supported. Add any secondary tracks and optional prose highlights separately. Leave uncertain classifications open for review.

Use `uv run cwm identify SOURCE --title TITLE` before allocating IDs. Format the changed file with `uv run cwm format --write data/papers/ID.yaml`. Run `uv run cwm check --allow-draft` for incomplete data, then `uv run cwm check` for readiness. CI runs the final validation on the merge candidate. A local build is a preview. PRs cannot publish.

## Discovery and audits

### Scheduled maintenance

Catalog maintenance runs daily for incremental arXiv updates and weekly for publication and release leads across the entire due catalog. Failed lookups remain eligible for the next run. Changes to access flags for exact Hugging Face model and dataset IDs are research leads only. An unavailable card does not prove a change. It resumes overlapping category windows, screens candidates once in synchronous groups, prepares up to three proposals and submits at most one ready proposal per run. Unavailable sources are inconclusive. Use `cwm audit` for link checks and `cwm enrich` for coverage gaps. Open-ended searches use [discover-papers](.agents/skills/discover-papers/SKILL.md) and the same submission process.

1. Review [automation policy](config/automation.yaml) and [model settings](config/agents.yaml). Confirm pricing and model availability first. The HTTPS endpoint must support the APIs used by its tasks. Keep credentials in Secrets. Screening uses the Responses API with structured outputs. Intake and review use Chat Completions with tools. Run **Catalog maintenance** manually with task `status` and checkpoint `initialize` only for a new queue. Use a separate repository per deployment.
2. Enable scheduling with variable `CWM_MAINTENANCE=true`. Paid calls require `CWM_PAID=true` and `LLM_API_KEY`. Submission separately requires `CWM_SUBMIT=true` and the App. These gates also apply to manual runs. The scheduled queue targets one ready proposal and creates at most one PR per run. A stale proposal moves to manual review without consuming the submission slot. The local ledger covers maintenance only. Configure separate provider spending limits for intake and review.
3. Each run restores a trusted main checkpoint and saves a SQLite artifact for 30 days, including outstanding cost reservations. No daemon or state branch is required. Artifacts on a public repository may be public. Process public sources only. Inspect failed windows and manual cases in job logs. After a timeout, inspect outstanding calls. Dispatch `reconcile` with the call ID to retain the full reservation before using `retry` for retryable candidates. Recovery skips missing artifacts only when Actions confirms the paid step was skipped. If a paid step may have run, stop paid jobs, reconcile provider usage and dispatch with the last valid run ID after accounting for any missing charges. Never reset a live budget to recover from a failed run. Keep an external backup before extended pauses.
4. For offline troubleshooting, point `CWM_RUNTIME` outside Git at a copy containing `maintenance.sqlite3`. Use `uv run cwm maintain status --candidate ID` for a stored proposal and its evidence, `uv run cwm maintain daily --dry-run --limit 500` or `uv run cwm maintain --help`. Local paid processing and submission require separate authorization. A changed paper or existing PR may require manual reconciliation.

## Incremental technical facts

Use the formal catalog to identify missing or partially inspected modules and prepare a targeted correction. The report distinguishes field presence (including explicitly unknown values) from review coverage. It includes all formal papers by default; filter on a permanent ID or module to see record-level details.

```bash
uv run cwm enrich > ~/Documents/Awesome-Code-World-Model/coverage.json
uv run cwm enrich --paper worldrender --module datasets --module conditioning
uv run cwm enrich --proposal ~/Documents/Awesome-Code-World-Model/worldrender.yaml
```

Choose applicable questions from the [module investigation guide](docs/data-guide.md#associated-technical-facts), according to actual contributions and primary sources. Copy the existing source record to an external draft, preserve its permanent identity, dates, accepted facts and evidence. Add only evidence-backed changes, with partial coverage and the scope actually inspected. The proposal command reports a field-level before/after diff, validates the draft against the complete candidate catalog and checks whether the record could pass strict publication validation after human review. It leaves the worktree untouched. Inspect the diff and evidence, then use the [add-paper skill](.agents/skills/add-paper/SKILL.md) to submit a targeted PR and obtain independent review.

## Agent skills

- [Add a paper](.agents/skills/add-paper/SKILL.md) for draft preparation.
- [Review a paper](.agents/skills/review-paper/SKILL.md) for independent checks.
- [Query papers](.agents/skills/query-papers/SKILL.md) for searches, comparisons and citations.
- [Discover papers](.agents/skills/discover-papers/SKILL.md) for open-ended research.
- [Audit links](.agents/skills/audit-links/SKILL.md) for link repairs and release review.

## Development and tests

Install uv and Node.js 22. From a trusted checkout, sync Python 3.12 and install Chromium:

```bash
uv sync --locked --all-groups
uv run --all-groups playwright install chromium
```

The checkout provides the data, templates and site assets. Keep the project installed in editable mode. Core (`uv sync --locked --no-dev`) includes Pydantic for configuration, deterministic validation, approval checks and publication. Add `--group agent` for model research and PDF processing. The default dev group adds Ruff, pytest and Playwright. Run the complete suite with `--all-groups`. Change dependencies in `pyproject.toml`, regenerate `uv.lock` with `uv lock` and review both files together. CI installs from the lock file. Privileged jobs use the setup action and package from the trusted base only.

Validate the schema and data, synchronize the generated repository documents, build the site, and run the test suite:

```bash
uv run cwm format --check
uv run cwm sync-docs
uv run cwm internal validate
uv run --all-groups pytest -v --reuse-site
for file in site/*.js site/query.cjs; do node --check "$file" || exit 1; done
node --test tests/home.test.cjs
```

The CI command `cwm internal validate` validates the schema and records, compares generated documents and builds `dist/` from the same revision. Use `--reuse-site` only immediately after that build. Standalone pytest builds a fresh site.

Use `uv run cwm --help` to list commands. Use `uv run --no-dev cwm check` for a minimal installation and `uv run --group agent cwm internal issue --help` for issue intake. Run `uv run ruff check` and `uv run ruff format --check` before submission. The Python suite includes browser tests. Use `uv run --all-groups pytest -v tests/test_browser_home.py` to target the library's browser behavior, and set `CWM_TEST_RESULTS` to an external directory when saving screenshots.

For automation, use `cwm check --format json` for validation diagnostics and `cwm query --ids` for selection results. A nonzero exit indicates failure. For `check`, `build` and `sync-docs`, `--format json` returns one final diagnostic array. An empty array and exit status zero indicate success. Document drift and operational failures produce diagnostics and a nonzero exit. Invalid arguments can fail before any JSON output. Read warnings on stderr. `cwm review --base BASE_SHA` produces a local diff checklist without contacting a model.

## Local preview

```bash
uv run cwm build --out dist
uv run cwm serve
```

Open http://localhost:8000. Both `index.html` and `papers.html` use the same library template and support direct `file://` browsing with the generated `catalog.js`. The no-script fallback links to the static README and machine-readable records.

## Maintenance

The sole source for paper records is `data/papers/<id>.yaml`. Edit the [schema modules](schema/) for structural changes and run `uv run cwm schema --check`. The build exports the self-contained `dist/schema.json`; `uv run cwm schema --out dist/schema.json` can export it independently. Update [data/vocabularies.yaml](data/vocabularies.yaml) to introduce or refine controlled terms with a concrete retrieval use case. Maintain definitions, aliases, object applicability and strict parent relations there; synchronize any static form options. Validate object relationships in the catalog validator and avoid duplicating controlled vocabulary values in schema enums. In pre-alpha development, migrate all source records and their consumers with each schema change. Retain research facts and human verification status in purely structural migrations.

### Curate the reading taxonomy

The [curated reading taxonomy](data/taxonomy/) is independent of paper inclusion. For structural changes, use a separate editorial PR. Edit the appropriate Tab YAML with a stable node ID, title, research question, boundary, and ordered members. A member references a permanent paper ID and optionally its stable dataset or benchmark ID. Put the reason for including that exact work or object in the node. Keep existing node IDs when moving or renaming nodes. Benchmarks and datasets derive cross-direction membership from the intersection of exact object keys across Generation and Understanding.

Check the full catalog, generated curation index and website before submitting. CI reports the direct member, reason and ordering changes. A maintainer reviews editorial selection; new or corrected research facts go through their own paper review and approval. An uncategorized work remains discoverable and citable.

Never edit generated `README.md`, `docs/benchmarks.md` or `dist/` directly. Change source data or templates and run `uv run cwm sync-docs` to synchronize tracked documents. `uv run cwm check --docs` compares the generated content without modifying files. The site build renders the current documents in memory and replaces only its dedicated output directory; use an empty directory or a previous site generation. CI reports drift for all changes and permits deferred document synchronization for data-only changes, including paper membership additions. The trusted publishing workflow archives generated documents. Never commit `dist/`. Only the benchmark atlas in `docs/` is generated. Markdown filenames under `docs/` use lowercase kebab-case.

Maintain [data/news.yaml](data/news.yaml) as the sole public update source. Check existing entries for overlap and record significant collection, feature, data structure and interface changes once in concise English, newest dates first. The build publishes these updates in the README and website and as `dist/news.json`. Git history records routine implementation and maintenance. Do not maintain a separate CHANGELOG or duplicate update document. Keep local research captures, reports, screenshots and archives outside the worktree.

The static frontend builds with Python, Jinja2, ruamel.yaml and JSON Schema. Use `uv run cwm format --write` to format cards and `--check` for a read-only check, optionally followed by specific filenames. Programmatic changes use `read_paper` and `write_paper` from `src/cwm/catalog/format_papers.py` to preserve comments and values. The build needs no npm compilation, database or model API.

- `src/cwm/catalog/` loads, parses, validates and resolves source identities, controlled vocabularies, module coverage and editorial curation; `src/cwm/publishing/` owns machine projections and rendering.
- `src/cwm/intake/` handles proposal preparation, submission, audit and enrichment. `src/cwm/maintenance/` discovers candidates and updates. `src/cwm/agents/` shares read-only tools and bounded Pydantic AI calls; `src/cwm/review/` owns independent review and the approval gate. Run maintenance commands with `uv run cwm` from the root.
- `site/identity.js` resolves identities and preferred publications; `site/query.js` contains the shared parser, selector and sorting API; `site/query-export.js` produces data exports; `site/search-ui.js` holds presentation presets, URL and search UI settings.
- `site/views.js` renders record, detail and comparison views; `site/app.js` manages interactions, history and display settings.
- `site/style.css` and `site/home.css` provide document and library styles. Preserve the navy, white and pink identity, accessible status labels, keyboard operation and responsive layout.
- `templates/` defines site and repository document layouts. `site/fonts/` contains bundled fonts and licenses.

Preserve permanent paper URLs, display preferences and independent query/display state. Update query documentation with interface changes. The [data guide](docs/data-guide.md#data-interfaces) documents published data contracts.

## GitHub Actions and permissions

### Configuration

Install a dedicated GitHub App on this repository only. Grant read access to Actions and issues, and write access to contents, pull requests and commit statuses. Keep the App outside all bypass lists. Set variables `CWM_APP_ID` and `CWM_APP_BOT_ID` (the numeric ID of the App bot account), and secret `CWM_APP_PRIVATE_KEY`. The App creates PRs so ordinary workflows fire. Also grant the App Checks write permission. The research job has no App key. Keep fork workflows read-only.

Independent review is enabled in `config/automation.yaml`. Set a separate `REVIEW_LLM_API_KEY` and confirm endpoint prices and model availability before rollout. Missing credentials block approval. The public repository owner is implicitly eligible for personal repositories. Configure additional maintainers by login. Set a separate provider spending cap. The hourly limit counts non-skipped PR review runs, including failures and some unrelated PRs. Concurrency controls alone do not limit spend. Request a fresh review with `/review` or workflow dispatch. Re-running a previous job cannot start paid review. Never run privileged jobs from feature branches. Protect changes to workflows, policy, skills, lock files and tooling.

### First installation

A workflow introduced by a PR cannot act as its own trusted reviewer. Use the existing protected review process for the installation, with independent human review of the infrastructure and any mechanical data migration. Review earlier catalog changes separately. Compare the paper directory against the immediate pre-migration revision, check the exact transformation on every file and run the strict suite. Do not add a size or mixed-change exemption to the live paper gate. Require the new App checks after they have run on a test PR. Publication stays blocked until a protected merge has a successful App status.

### Repository settings and recovery

Protect main before enabling automation. Require independent PR review, dismiss stale approvals, require approval of the latest reviewable push and require an up-to-date branch. Require `validate` from Actions and `cwm/review` from the designated App. Disable direct pushes, bypasses, force pushes and deletion. Enable squash and repository auto-merge. After a dry run with checks visible, set `CWM_AUTO_MERGE=true`. Only eligible paper changes opt in automatically.

The unprivileged review event supplies a PR number. **Check current approval** runs trusted main code and rechecks the current PR via GitHub. Dispatch it manually with the PR number after event or permission failures. For a missing or stale research check request a fresh review and approve the new summary. Fork workflows may need permission to start. Validate real events and protections with a test PR before relying on unattended runs.

## GitHub Pages deployment

Use GitHub Actions as the Pages source. Deployment checks the current protected main SHA, associated merged PR and App status. It builds the site from approved records, retains README and benchmark documents as an artifact and never pushes to main. When the deployment summary reports drift, apply the generated patch from the matching revision or run `uv run cwm sync-docs` in a reviewed documentation change. Data-only changes can defer snapshot drift.

### Community snapshots and failure recovery

The publish workflow refreshes community signals via `--community-signals --signal-cache PATH` and caches dated snapshots outside the tracked repository. Use `STAR_GITHUB_TOKEN` as an optional read-only secret for public repository counts; the workflow falls back to its Actions token. Use `--github-stars` to refresh GitHub counts alone.

Hugging Face upvotes use exact arXiv identities, prioritizing indexed Hugging Face paper links. Refresh batches requests and pauses on rate limits or service failures. Daily rankings require a verified source and date. Missing credentials or unsuccessful requests retain the last valid snapshot when available. Unknown counts stay absent. See [resource semantics](docs/data-guide.md#resource-and-release-semantics) for interpretation.
