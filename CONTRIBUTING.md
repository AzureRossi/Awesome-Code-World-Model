# Contributing

## Repository identity

[CITATION.cff](CITATION.cff) defines the upstream repository, description, authors and initial release date. Tracked Markdown, project citations and stars always use that identity. Running `cwm sync-readme` on a fork produces the same files as upstream.

The static site uses `cwm build --repository owner/name`, then `GITHUB_REPOSITORY`, then the upstream repository. This controls deployment URLs, feeds and contribution links. Local Git remotes have no effect.

## Submit with your agent

Give the [add-paper skill](.agents/skills/add-paper/SKILL.md) one primary link. Confirm the proposed facts, sources, open questions and optional reading suggestions. Submit the reviewed diff from your fork. Use a draft PR for incomplete records. A complete proposal can start ready for review. Corrections preserve the permanent ID, first publication and existing evidence.

## Submit through an issue

Choose **Bug report**, **Feature request** or a blank issue for general feedback.

For a paper or project, use [Quick paper suggestion](.github/ISSUE_TEMPLATE/quick.yml). Ensure the repository has both `paper` and `to-pr` labels. The form applies `paper`. A human with write access adds `to-pr` last to authorize intake.

arXiv metadata can seed a draft without a model. Other sources can require model access or manual investigation. Automated intake accepts a complete validated proposal. Pydantic AI can request one correction within the original usage limits. Unresolved errors require manual follow-up. No invalid patch is silently trimmed to fit. The workflow rechecks both live labels, permissions and main revision. Both automated entry points check open PRs for matching paths and publication identifiers before creating a fresh one-file branch. If branch creation succeeds but opening the PR fails, inspect the branch and open the missing PR manually. Existing refs are never overwritten. Use only public information.

<div id="add-a-record"></div>
<div id="technical-evidence"></div>

## Automatic review and human approval

1. All three sources (author PR, Quick Issue and maintenance) use the same CI and independent review. The trusted reviewer reads bounded data blobs, fetches sources independently and updates one comment for the head and base. Automated proposals contain one paper. In a multi-paper PR, every paper needs its own inspected primary citation, including paper ID, URL and location. After successful PR validation, the reviewer runs from trusted main for the matching head. If GitHub omits the PR association (for example on a fork), a maintainer can request `/review` on the ready PR. Actions posts a `cwm/research #N` commit status on the reviewed head. The comment names the head and trusted base.
2. Fix errors and mark a complete PR ready. For optional reading suggestions include stable node IDs in the paper or exact object's `taxonomy` field, with a reason when useful. The reviewer can agree, disagree or propose a strong additional match. Apply accepted edits to the same PR before final approval. A suggestion alone never edits a file or blocks inclusion.
3. An independent maintainer checks primary evidence, the module list and the final diff, then selects **Approve** after the current research check completes. A configured owner or maintainer needs live write permission. The PR author and original issue author are excluded. A changed revision needs fresh review. Disabled, incomplete or unsupported research blocks paper approval. Draft PRs wait for readiness. Ordinary discussion does not consume the hourly research quota.
4. On a review decision, a read-only job checks the research status and the latest human reviews for that revision. Wait for validation, research and independent approval, then merge manually. For owner-authored proposals or an organization repository, configure an independent human with write access in `review.maintainers`. Keep PRs within `review.max_papers` and set provider spending limits for reviews separately from the maintenance budget. After a fresh review, approve again. No workflow approves or merges papers. Keep unrelated engineering changes separate.

### Confirm technical modules

Use `partial` with scope and evidence for newly examined modules. A maintainer can request a change to `reviewed` on the proposal before final review. The summary lists each requested confirmation. Approve only after independently checking each scope. Otherwise change it back to partial. An unchanged reviewed module cannot carry over when its underlying facts change. Renew its evidence or mark it partial. No bot writes approval into the paper.

### Independent manual research review

Follow [review-paper](.agents/skills/review-paper/SKILL.md) in a fresh trusted session. Never install or execute PR code with secrets. Reconstruct the work from primary sources, report limitations and resolve substantive disagreements before approving.

## Submit and review a paper record

Propose one primary track from the [controlled terms](src/cwm/schema/terms/) when supported. Add any secondary tracks, supported tasks, application domains and optional prose highlights separately. Leave uncertain classifications open for review.

Use `uv run cwm identify SOURCE --title TITLE` before allocating IDs. Format the changed file with `uv run cwm format --write data/papers/ID.yaml`. Run `uv run cwm check --allow-draft` for incomplete data, then `uv run cwm check` for readiness. CI runs the final validation on the merge candidate. A local build is a preview. PRs cannot publish.

## Discovery and audits

### Scheduled maintenance

Catalog maintenance runs daily for incremental arXiv updates and weekly for publication and release leads across the entire due catalog. Failed lookups remain eligible for the next run. Changes to access flags for exact Hugging Face model and dataset IDs are research leads only. An unavailable card does not prove a change. It resumes overlapping category windows, screens candidates once in synchronous groups, prepares one proposal per scheduled run and submits at most one ready proposal. Local preparation accepts an explicit limit up to three. Unavailable sources are inconclusive. Use `cwm audit` for link checks and `cwm enrich` for coverage gaps. Open-ended searches use [discover-papers](.agents/skills/discover-papers/SKILL.md) and the same submission process.

1. Review [automation policy](config/automation.yaml) and [model settings](config/agents.yaml). Confirm pricing and model availability first. The HTTPS endpoint must support the APIs used by its tasks. Keep credentials in Secrets. Screening, intake and review use the Responses API. Intake and review also require function tools. Run **Catalog maintenance** manually with task `status` and checkpoint `initialize` only for a new queue. Use a separate repository per deployment.
2. Set `maintenance.enabled` in `config/automation.yaml` to run the full Daily and Weekly workflows, including manual dispatch. Supply `LLM_API_KEY` and allow Actions to create PRs. Daily screens the newest publications first, up to `daily_limit`. Weekly investigates changes to catalog entries. Each run prepares at most one proposal. A separate job submits validated proposals. New records with incomplete coverage open as draft PRs. Checkpoints, status and recovery remain available when disabled.
   The monthly budget covers estimated maintenance spend and outstanding reservations. Issue intake and independent review are billed separately. Set an account spending limit with your provider. Local research requires `--paid` and local submission requires an explicit repository.
3. Each run restores a trusted main checkpoint and saves a SQLite artifact for 30 days, including outstanding cost reservations. No daemon or state branch is required. Artifacts on a public repository may be public. Process public sources only. Inspect failed windows and manual cases in job logs. After a timeout, inspect outstanding calls. Dispatch `reconcile` with the call ID to retain the full reservation before using `retry` for retryable candidates. Recovery skips missing artifacts only when Actions confirms the paid step was skipped. If a paid step may have run, stop paid jobs, reconcile provider usage and dispatch with the last valid run ID after accounting for any missing charges. Never reset a live budget to recover from a failed run. Keep an external backup before extended pauses.
4. For offline troubleshooting, point `CWM_RUNTIME` outside Git at a copy containing `maintenance.sqlite3`. Use `uv run cwm maintain status --candidate ID` for a stored proposal and its evidence, `uv run cwm maintain daily --dry-run` or `uv run cwm maintain --help`. Local paid processing and submission require separate authorization. A changed paper or existing PR may require manual reconciliation.

## Incremental technical facts

Use the formal catalog to identify missing or partially inspected modules and prepare a targeted correction. The report distinguishes field presence (including explicitly unknown values) from review coverage. It includes all formal papers by default; filter on a permanent ID or module to see record-level details.

```bash
uv run cwm enrich > ~/Documents/Awesome-Code-World-Model/coverage.json
uv run cwm enrich --paper worldrender --module datasets --module conditioning
uv run cwm enrich --proposal ~/Documents/Awesome-Code-World-Model/worldrender.yaml
```

Choose applicable questions from the [field definitions](src/cwm/schema/), according to actual contributions and primary sources. Copy the existing source record to an external draft, preserve its permanent identity, dates, accepted facts and evidence. Add only evidence-backed changes, with partial coverage and the scope actually inspected. The proposal command reports a field-level before/after diff, validates the draft against the complete candidate catalog and checks whether the record could pass strict publication validation after human review. It leaves the worktree untouched. Inspect the diff and evidence, then use the [add-paper skill](.agents/skills/add-paper/SKILL.md) to submit a targeted PR and obtain independent review.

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

The checkout provides the data, templates and site assets. Keep the project installed in editable mode. Core (`uv sync --locked --no-dev`) includes Pydantic for source models, configuration, deterministic validation, approval checks and publication. Add `--group agent` for model research and PDF processing. The default dev group adds Ruff, pytest and Playwright. Run the complete suite with `--all-groups`. Change dependencies in `pyproject.toml`, regenerate `uv.lock` with `uv lock` and review both files together. CI installs from the lock file. Privileged jobs use the setup action and package from the trusted base only, including executable source models and their validators.

Validate the schema and data, synchronize the generated repository documents, build the site, and run the test suite:

```bash
uv run cwm format --check
uv run cwm sync-readme
uv run cwm internal validate
uv run --all-groups pytest -v --reuse-site
for file in site/*.js site/query.cjs; do node --check "$file" || exit 1; done
node --test --test-concurrency=1 tests/home.test.cjs tests/query-editor.test.mjs
```

The default test suite runs offline. Use `CWM_LIVE=1 uv run --all-groups pytest -vs tests/test_live.py` to check arXiv, PDF extraction, GitHub and Hugging Face. The **Validate collection** manual run with **live** selected runs only these public checks and skips deployment. For billable screening, intake and independent review of one sample, also set `CWM_LIVE_PAID=1` locally and supply `LLM_API_KEY` through the environment. These tests never submit a proposal or update the catalog.

The CI command `cwm internal validate` validates the schema and records, compares generated documents and builds `dist/` from the same revision. Use `--reuse-site` only immediately after that build. Standalone pytest builds a fresh site.

Use `uv run cwm --help` to list commands. Use `uv run --no-dev cwm check` for a minimal installation and `uv run --group agent cwm internal issue --help` for issue intake. Run `uv run ruff check` and `uv run ruff format --check` before submission. The Python suite includes browser tests. Use `uv run --all-groups pytest -v tests/test_browser_home.py` to target the library's browser behavior, and set `CWM_TEST_RESULTS` to an external directory when saving screenshots.

For automation, use `cwm check --format json` for validation diagnostics and `cwm query --ids` for selection results. A nonzero exit indicates failure. For `check`, `build` and `sync-readme`, `--format json` returns one final diagnostic array. An empty array and exit status zero indicate success. README drift and operational failures produce diagnostics and a nonzero exit. Invalid arguments can fail before any JSON output. Read warnings on stderr. `cwm review --base BASE_SHA` produces a local diff checklist without contacting a model.

## Local preview

Run `uv run cwm preview` and open http://127.0.0.1:8000. Use `uv run cwm preview --mock` for a temporary site with sample metrics and a working Trending calendar. Both commands run offline and leave `data/metrics.json` and `dist/` untouched.

- `uv run cwm metrics` refreshes [data/metrics.json](data/metrics.json) locally. Set a read-only `GITHUB_TOKEN` or `GH_TOKEN` for stars. Without it, only Hugging Face is refreshed. The command never submits changes.
- `uv run cwm build` builds `dist/` offline. Open `dist/index.html` directly or run `uv run cwm serve`. The old `papers.html` link forwards queries to the index.

## Maintenance

The sole source for paper records is `data/papers/<id>.yaml`. Edit the [Pydantic source models](src/cwm/schema/) for structural changes and run `uv run cwm schema --check`. The build generates the self-contained `dist/schema.json` and `dist/taxonomy.schema.json`; `uv run cwm schema --out dist/schema.json` can export it independently. Update [src/cwm/schema/terms/](src/cwm/schema/terms/) to introduce or refine controlled terms with a concrete retrieval use case. Maintain term labels, definitions, aliases and strict parent relations alongside the Python literal types. Schema checks verify that documentation covers the legal IDs; synchronize any static form options. Use the catalog validator for reference and cross-object rules. In pre-alpha development, migrate all source records and their consumers with each schema change. Retain research facts and human verification status in purely structural migrations. Technical details use flat source paths and six navigation groups generated from the same model definitions. The older reported work descriptors remain available for review during the next digest; fill scoped object facts for new research.

### Curate the reading taxonomy

The [research taxonomy](data/taxonomy/) defines ordered themes under each tab. Each tab or node may contain an optional Markdown `content` field. Keep research distinctions, evidence and editorial reasoning in that single body. Write concise natural English, and omit content when a title and member list suffice. Link to a catalog paper with `[Paper](paper:permanent-id)` or to a topic with `[Topic](topic:node-id)`. A link creates no topic membership. External links must be HTTPS; images must reference ordinary local files shipped from `site/` using site-relative paths such as `images/diagram.png`. Raw HTML is rendered as text. The offline build validates references and renders the article. Keep existing node IDs when moving or renaming nodes. Edit definitions in a structural editorial PR. Paper proposals may include existing node IDs in paper-level or dataset/benchmark-level `taxonomy` lists, with optional reasons and order. Benchmarks and datasets derive cross-direction membership when the same object belongs to more than one research direction.

Check the full catalog and derived curation indexes. A maintainer confirms topic placement during paper review. An uncategorized work remains discoverable.

Never edit generated `README.md` or `dist/` directly. Change source data or templates and run `uv run cwm sync-readme` to regenerate README.md. `uv run cwm check` compares the generated README without modifying files. The site build renders the current documents in memory and replaces only its dedicated output directory; use an empty directory or a previous site generation. CI reports drift for all changes and permits deferred document synchronization for data-only changes, including paper membership additions. Never commit `dist/`.

Leave [data/news.yaml](data/news.yaml) unchanged by default. Reserve News for major announcements that every reader should see, such as a major research release or a substantial expansion of the collection. Routine paper additions belong in the feeds. Keep refactors, schema changes, automation, documentation, fixes and small interface updates in Git history. If in doubt, omit the entry.

Use this single file for public announcements. Each entry has a date, a complete sentence in `body` using inline Markdown (`**bold**`, `*italic*`, `` `code` ``, `[text](url)` or `[text](paper:<id>)`), a `kind` (`paper` for paper releases, `code`, `weights`, `data` or `benchmark` for separate resource releases, `feature` for site updates by default, `announcement` for project milestones) and optional `links` badges (`{kind: arxiv|code|project|data|weights|hf|blog|video|docs, url}` or `{paper: <id>}`). The build validates kinds, links and paper references. Write each announcement once in concise English, newest first. The build publishes these updates in the README and website and as `dist/news.json`. Git history records routine implementation and maintenance. Do not maintain a separate CHANGELOG or duplicate update document. For a verified paper-wide update that warrants News, an optional event such as `event: {id: example-training-release, paper: example, type: code_released}` creates a dated feed entry. Use an immutable event ID and the actual paper ID. Keep local research captures, reports, screenshots and archives outside the worktree.

The static frontend builds with Python, Jinja2, ruamel.yaml and Pydantic. Use `uv run cwm format --write` to format cards and `--check` for a read-only check, optionally followed by specific filenames. Programmatic changes use `read_paper` and `write_paper` from `src/cwm/catalog/format_papers.py` to preserve comments and values. Python builds publish the tracked frontend bundles and need no npm compilation, database or model API. After changing frontend JavaScript or CSS, run `npm --prefix frontend ci` and `npm --prefix frontend run build`. Frontend CI rebuilds the bundles and license notices and checks that they match.

- `src/cwm/catalog/` loads, parses, validates and resolves source identities, controlled vocabularies, module coverage and editorial curation; `src/cwm/publishing/` owns machine projections and rendering.
- `src/cwm/intake/` handles proposal preparation, submission, audit and enrichment. `src/cwm/maintenance/` discovers candidates and updates, manages queues and budgets, and invokes single-paper intake. `src/cwm/agents/` shares read-only tools and bounded Pydantic AI calls; `src/cwm/review/` owns independent review and human approval checks. Run maintenance commands with `uv run cwm` from the root.
- `site/identity.js` resolves identities and preferred publications; `site/query.js` contains the shared selector and sorting API, using the restricted parser in `site/expression.js`; `site/query-export.js` produces data exports; `site/search-ui.js` holds presentation presets, URL and search UI settings.
- `site/views.js` renders record, detail and comparison views; `site/app.js` manages interactions, history and display settings.
- `site/style.css` and `site/home.css` provide shared and library styles. Preserve the navy, white and pink identity, accessible status labels, keyboard operation and responsive layout.
- `templates/` defines site and repository document layouts. `site/fonts/` contains bundled fonts and licenses.

Preserve permanent paper URLs, display preferences and independent query/display state. Filters edit a draft selection using the shared field catalog and query AST, with same-field alternatives and same-object predicates. The technical groups expose queryable categorical values, booleans and numeric or date ranges from the field catalog. Free-text and deeper nested conditions remain available in the Query Bar. A retained Query expression is conjoined separately with facet predicates, even for the same collection. Edit that expression in the Query Bar to bind its predicates to the same object as a facet. Customize edits only the active Card, Table or Compare display preference. Update query documentation with interface changes. The deployed `index.json` links to field definitions and data exports.

## GitHub Actions and permissions

Use the built-in `GITHUB_TOKEN`. Jobs request their own permissions. Keep the repository default read-only and enable **Allow GitHub Actions to create and approve pull requests** for automated submissions and the metrics fallback. Workflows only create PRs. Keep fork runs read-only and never send them secrets.

Set one Actions secret, `LLM_API_KEY`, for model-backed intake and independent review. Check model availability, prices and provider spending limits before enabling runs. Review is enabled in `config/automation.yaml`. The repository owner is eligible on personal repositories. List additional maintainers in that file. Research uses a fresh session, a trusted main checkout and read-only tools. Only the separate publisher can write the report. The hourly limit counts non-skipped PR review runs, including failures.

Ready automated proposals dispatch **Automated paper review** on main. GitHub can require **Approve workflows to run** for [CI on Actions-created PRs](https://docs.github.com/en/actions/concepts/security/github_token). This starts tests and does not approve the paper. For recovery, use `/review` or dispatch a new review on main with the PR number. Re-running an old job cannot initiate paid research.

Without branch rules, approval checks provide feedback and anyone with write access can bypass review. Require pull requests and dismiss stale approvals in GitHub settings if server-side enforcement is needed. The approval check also binds independent research to the current head and base revisions. Review changes to workflows, tooling and policy before merging.

## GitHub Pages deployment

Select GitHub Actions as the Pages source. **Validate collection** runs on main pushes and manual dispatch. Only a passing main revision can call the deployment workflow. The site reports `published` for this build and `preview` locally. Publication describes deployment, not independent verification. Review history lives on each PR. Use `uv run cwm sync-readme` to reconcile README drift after data-only updates. After deployment, check the published llms.txt, index.json, fields.json, vocabularies.json and a linked paper record. Open the contribution Skill from the copied prompt and verify that it targets the intended repository.

### Daily metrics

[Record community metrics](.github/workflows/metrics.yml) runs the same `cwm metrics` command daily at 03:47 UTC or on manual dispatch. Each repository or arXiv ID has one UTC check time and a series of daily change points. Failed requests retain dated counts. Explicitly private repositories are removed. A complete outage fails without rewriting the file.

The collector has read-only access. A separate job updates only `data/metrics.json` using its previous blob SHA. It retries once before opening a fallback PR. Resolve an existing fallback before retrying. A direct write explicitly dispatches **Validate collection** on main because token-authored pushes do not trigger push workflows.
