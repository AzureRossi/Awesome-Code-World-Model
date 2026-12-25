# Contributing

## Repository identity

[CITATION.cff](CITATION.cff) defines the upstream repository, description, authors and initial release date. Tracked Markdown, project citations and stars always use that identity. Running `cwm sync-readme` on a fork produces the same files as upstream.

Builds default to preview. The deployment workflow uses `cwm build --published` to mark the validated snapshot. Only local `cwm preview --mock` uses synthetic community metrics. The static site uses `cwm build --repository owner/name`, defaulting to the upstream repository. This controls deployment URLs, feeds and contribution links. Local Git remotes have no effect.

## Automated titles

Use `bot(scope): action target` for bot-created issues, pull requests and commit subjects. Use the same title for a pull request and its commit, including drafts.

| Source | Title |
| --- | --- |
| Newly discovered paper | `bot(discovery): add <title>` |
| Existing paper update | `bot(maintenance): update <title>` |
| Paper proposal from a Quick Issue | `bot(intake): add <title>` |
| Community metrics update | `bot(metrics): refresh community statistics` |

Human submissions through the Quick paper suggestion form keep `[Suggestion]`.

## Submit with your agent

Give the [add-paper skill](.agents/skills/add-paper/SKILL.md) one primary link. Confirm the proposed facts, sources, open questions and optional reading suggestions. Submit the reviewed diff from your fork. Use a draft PR for incomplete records. A complete proposal can start ready for review. Corrections preserve the permanent ID, first publication and existing evidence.

## Submit through an issue

Choose **Bug report**, **Feature request** or a blank issue for general feedback.

For a paper or project, use [Quick paper suggestion](.github/ISSUE_TEMPLATE/quick.yml). Ensure the repository has both `paper` and `to-pr` labels. The form applies `paper`. A human with write access adds `to-pr` last to authorize intake.

arXiv metadata can seed a draft without a model. Other sources can require model access or manual investigation. Automated intake accepts a complete validated proposal. Pydantic AI can request one correction within the original usage limits. Unresolved errors require manual follow-up. No invalid patch is silently trimmed to fit. The workflow rechecks both live labels, permissions and main revision. Both automated entry points check open PRs for matching paths and publication identifiers before creating a fresh one-file branch. If branch creation succeeds but opening the PR fails, inspect the branch and open the missing PR manually. Existing refs are never overwritten. Use only public information.

If preparation or publication fails, check the bot's issue comment and the linked Actions run. If research reaches a usage limit after fetching a matching arXiv record, intake discards the model output and can submit the validated bibliography alone as a draft. The issue and draft notes flag the missing research. Verify scope and complete the record before requesting review. Other model failures stop the run and report a sanitized reason. A manual review warning means intake completed without a draft. Read the job summary for review notes. Check for an existing PR or `paper/issue-<number>` branch before retrying. Removing and reapplying `to-pr` starts a new attempt and may incur model charges.

<div id="add-a-record"></div>
<div id="technical-evidence"></div>

## Automatic review and human approval

1. All three sources (author PR, Quick Issue and maintenance) use the same CI and **Automated paper review** workflow. The AI reviewer checks proposed changes against primary sources and reports unsupported claims. The trusted reviewer reads bounded data blobs, fetches sources independently and updates one comment for the head and base. Automated proposals contain one paper. In a multi-paper PR, every paper needs its own inspected primary citation, including paper ID, URL and location. After successful PR validation, the reviewer runs from trusted main for the matching head. If GitHub omits the PR association (for example on a fork), a maintainer can request `/review` on the ready PR. Actions posts a `Paper review #N` commit status on the reviewed head. The comment names the head and trusted base.
2. Fix errors and mark a complete PR ready. For optional reading suggestions include stable node IDs in the paper or exact object's `taxonomy` field, with a reason when useful. The reviewer can agree, disagree or propose a strong additional match. Apply accepted edits to the same PR before final approval. A suggestion alone never edits a file or blocks inclusion.
3. An independent maintainer checks primary evidence, the module list and the final diff, then selects **Approve** after the automated paper review passes. A configured owner or maintainer needs live write permission. The PR author and original issue author are excluded. A changed revision needs fresh review. Approval requires an enabled, completed review with supporting evidence. Draft PRs wait for readiness. Ordinary discussion does not consume the hourly review quota.
4. On a review decision, a read-only job checks the automated paper review status and the latest human reviews for that revision. Wait for validation, automated paper review and independent human approval, then merge manually. For owner-authored proposals or an organization repository, configure an independent human with write access in `review.maintainers`. Keep PRs within `review.max_papers`. After a fresh review, approve again. No workflow approves or merges papers. Keep unrelated engineering changes separate.

**Changes required** lists P0 issues (identity, eligibility or loss of facts) and P1 issues (material factual or evidence errors). Fix those before approval. P2 suggestions are optional and limited to three. **Review incomplete** means verification could not finish. Check the failed source or job and request a fresh review. **Review passed** ends the required contributor edits.

The approval job reports **Ready to merge manually** for the displayed head and live main revision only. It checks the latest associated PR validation, including the strict build step. If GitHub omits the PR association or main advances, the job cannot confirm readiness. Update the branch and obtain fresh checks and approval. Recheck the displayed revisions before merging.

### Confirm technical modules

Review five areas independently — bibliography, classification, resources, technical_details and evaluations. Benchmarks and performance notes belong to evaluations. For a partial technical review, identify the inspected facts in the evidence location or note. A partial review gives no assurance about other fields in the same area.

Use `partial` with scope and evidence for newly examined modules. A maintainer can request a change to `reviewed` on the proposal before final review. The summary lists each requested confirmation. Approve only after independently checking each scope. Otherwise change it back to partial. An unchanged reviewed module cannot carry over when its underlying facts change. Renew its evidence or mark it partial. No bot writes approval into the paper.

### Independent manual research review

Follow [review-paper](.agents/skills/review-paper/SKILL.md) in a fresh trusted session. Never install or execute PR code with secrets. Reconstruct the work from primary sources, report limitations and resolve substantive disagreements before approving.

## Submit and review a paper record

Propose one primary track from the [controlled terms](src/cwm/schema/terms/) when supported. Add any secondary tracks, supported tasks, application domains and optional prose highlights separately. Leave uncertain classifications open for review.

Use `uv run cwm identify SOURCE --title TITLE` before allocating IDs. Format the changed file with `uv run cwm format --write data/papers/ID.yaml`. Run `uv run cwm check --allow-draft` for incomplete data, then `uv run cwm check` for readiness. CI runs the final validation on the merge candidate. A local build is a preview. PRs cannot publish.

## Discovery and audits

### Scheduled maintenance

Daily scans overlapping arXiv windows, screens up to 1,500 new candidates in publication order and passes revisions of existing papers to Weekly. Weekly checks Crossref, [Paper Copilot lists](https://github.com/papercopilot/paperlists), official project links, GitHub default branch revisions and releases, and Hugging Face revisions and access. Local GitHub checks use a read-only `GITHUB_TOKEN`. The first repository observation sets the baseline. Later activity prompts investigation only. Confirm conference leads against official proceedings or OpenReview before adding a venue. A DOI is optional. Failed reads stay eligible. A Hub access flag alone cannot establish a release. An update must address a detected change. The PR lists applied and unresolved leads, with unresolved work saved for manual follow-up.

For a matching arXiv preprint, Weekly can verify version and update dates directly from the harvested arXiv version history. It preserves the first submission and earlier evidence. A metadata check covers metadata alone. Changed titles and abstracts require inspection of the exact version before adoption. Use `cwm internal maintain retry --candidate ID` on a checkpoint copy for individual cases. Avoid replaying the entire queue to assess a past failure.

Screening batches and independent paper investigations each run with up to four workers, in consecutive stages. Weekly resource checks use the same bound. arXiv metadata and paper reads share one connection slot per process with at least 3.2 seconds between starts. OAI pagination and PR submission stay sequential. On a provider error, new work stops and outstanding responses are saved. An interrupted paid call stays in `waiting` until explicitly retried.

Each task processes its own queue. Every validated proposal gets a separate PR after a fresh duplicate check. Incomplete new records can open as drafts. Updates require strict validation. Each successful submission is saved separately. After interruption, the next run for that task submits any remaining prepared batch before starting new paid work. Daily first uses Luna for recall. Only clear exclusions stop there. Terra independently grades the remaining titles, abstracts and categories. Terra alone sets research priority. All `core` papers precede `relevant` papers regardless of Luna’s label. Terra exclusions and uncertain results stay deferred for inspection. An interrupted second pass resumes from the saved first decision on explicit retry. Within each group, papers first published today or in the preceding six UTC days come before older work. Each tier sorts by Hugging Face Daily Papers upvotes from the last seven days, then newer first-public dates and finally stable IDs. All tiers share one research allowance, so older work can use the full remaining amount. Missing counts default to zero. Votes never trigger research. Confirmed exclusions stay rejected even when optional details are unknown.

Daily stops starting new investigations at an estimated $0.65 per run and Weekly at $1.50. These thresholds cover deep research only. Up to four in-flight investigations can finish, so spending may exceed the threshold. Screening and independent PR reviews are billed separately. Each run starts a fresh allowance. SQLite records cache reads and writes at the configured 30-minute rates and links each investigation to its queue item. The `usage` section of `cwm maintain status` reports estimated maintenance spending by stage and model for the current UTC month (`month_spent`) and the checkpoint lifetime (`spent`). Older estimates retain their original rates.

1. Review [automation policy](config/automation.yaml) and [model settings](config/agents.yaml). Verify the provider's enforced spending limit before enabling paid work. Dry runs show queue and screening counts. After a call, the repository estimates cost from reported token usage and configured rates. Check actual charges with the provider. Screening, intake and review require the Responses API. Intake and review also require function tools.
2. Use a separate repository per deployment. Initialize a new queue once with **Catalog maintenance**, task `initialize`, with the checkpoint field empty. Supply `LLM_API_KEY`, allow Actions to create PRs and use the GitHub Actions workflow switch to enable or pause Daily and Weekly. Both scheduled and manual Daily and Weekly runs incur charges. Local `cwm maintain daily` and `cwm maintain weekly` use billable models by default and never submit PRs. Obtain authorization before running them. Use `--dry-run` for an offline preview.
3. SQLite checkpoints follow the repository’s Actions artifact retention setting. Use public data only. Keep an external backup before extended pauses. A provider refusal stops processing. Inspect the logs and provider usage before dispatching `retry`, which requeues failed or interrupted candidates, including legacy `waiting` records. Manual cases require individual review. Recovery skips only read-only inspections when state is missing. The checkpoint input accepts a previous run ID only. For other missing checkpoints, inspect prior work before selecting the last valid run ID.
4. Use an offline copy of `maintenance.sqlite3` in a directory outside Git. Run `uv run cwm maintain status --state-dir DIR --candidate ID` to inspect a proposal and its source, or `uv run cwm maintain weekly --state-dir DIR --dry-run` to inspect the backlog. The default directory is `~/Documents/Awesome-Code-World-Model/runtime`. The write job runs `cwm internal maintain submit --task daily --repository OWNER/REPO --state-dir DIR` (or `--task weekly`) only after successful preparation. Use `cwm audit` for link checks and `cwm coverage` for coverage gaps.

## Incremental technical facts

Use the formal catalog to identify missing or partially inspected modules and prepare a targeted correction. The report distinguishes field presence (including explicitly unknown values) from review coverage. It includes all formal papers by default; filter on a permanent ID or module to see record-level details.

```bash
uv run cwm coverage > ~/Documents/Awesome-Code-World-Model/coverage.json
uv run cwm coverage --paper worldrender --module technical_details --module evaluations
uv run cwm check-proposal ~/Documents/Awesome-Code-World-Model/worldrender.yaml
```

Choose applicable questions from the [field definitions](src/cwm/schema/), according to actual contributions and primary sources. Copy the existing source record to an external draft, preserve its permanent identity, dates, accepted facts and evidence. Add only evidence-backed changes, with partial coverage and the scope actually inspected. The proposal command reports a field-level before/after diff, validates the draft against the complete candidate catalog and checks whether the record could pass strict publication validation after human review. It leaves the worktree untouched. Inspect the diff and evidence, then use the [add-paper skill](.agents/skills/add-paper/SKILL.md) to submit a targeted PR and obtain independent review.

Memory is part of the `technical_details` review scope. Use `exists(technical_details.memory)` in the Paper Index to find papers with recorded memory details. Missing data leaves this question open.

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
uv run cwm schema
uv run cwm format
uv run cwm sync-readme
uv run cwm internal validate
uv run --all-groups pytest -v --reuse-site
for file in site/*.js; do node --check "$file" || exit 1; done
node --test --test-concurrency=1 tests/home.test.cjs tests/query-editor.test.mjs
```

Research downloads honor `https_proxy` and `no_proxy` (lowercase takes precedence over uppercase). Without an HTTPS proxy they connect directly. Use a trusted HTTP or HTTPS proxy that accepts CONNECT to public IP addresses. The reader does not accept proxy credentials. Fixed arXiv Atom requests run in process with a response size limit and no redirects. They share the arXiv rate limit with isolated agent reads.

The default test suite runs offline. Use `uv run --all-groups pytest --live -vs tests/test_live.py` to check arXiv, PDF extraction, GitHub and Hugging Face. The **Validate collection** manual run with **live** selected runs only these public checks and skips deployment. For billable screening, intake and independent review of one sample, supply `LLM_API_KEY` locally and run `uv run --all-groups pytest --live --llm -vs tests/test_live.py` with explicit authorization. These tests never submit a proposal or update the catalog.

The CI command `cwm internal validate` validates the schema and records, compares generated documents and builds `dist/` from the same revision. Use `--reuse-site` only immediately after that build. Standalone pytest builds a fresh site.

Run `uv run cwm internal check-transitions --base BASE_SHA` for transition checks, adding `--allow-draft` for a draft.

Use `uv run cwm --help` to list commands. Use `uv run --no-dev cwm check` for a minimal installation and `uv run --group agent cwm internal issue generate --help` for issue intake. Run `uv run ruff check` and `uv run ruff format --check` before submission. The Python suite includes browser tests. Use `uv run --all-groups pytest -v tests/test_browser_home.py` to target the library's browser behavior. Screenshots go to pytest’s per-test temporary directory.

For automation, use `cwm check --format json` for validation diagnostics. A nonzero exit indicates failure. For `check`, `build` and `sync-readme`, `--format json` returns one final diagnostic array. An empty array and exit status zero indicate success. README drift and operational failures produce diagnostics and a nonzero exit. Invalid arguments can fail before any JSON output. Read warnings on stderr. `cwm review --base BASE_SHA` produces a local diff checklist without contacting a model.

## Local preview

Run `uv run cwm preview` and open http://127.0.0.1:8000. Use `uv run cwm preview --mock` for a temporary site with sample metrics and a working Trending calendar. Both commands run offline and leave `data/metrics.json` and `dist/` untouched.

- `uv run cwm metrics` refreshes [data/metrics.json](data/metrics.json) locally. Set a read-only `GITHUB_TOKEN` for stars. Without it, only Hugging Face is refreshed. The command never submits changes.
- `uv run cwm build` builds `dist/` offline. Open `dist/index.html` directly or run `uv run cwm serve`. The old `papers.html` link forwards queries to the index.

## Maintenance

The sole source for paper records is `data/papers/<id>.yaml`. Edit the [Pydantic source models](src/cwm/schema/) for structural changes and run `uv run cwm schema`. The build generates the self-contained `dist/schema.json` and `dist/taxonomy.schema.json`; `uv run cwm schema --out dist/schema.json` can export it independently. Update [src/cwm/schema/terms/](src/cwm/schema/terms/) to introduce or refine controlled terms with a concrete retrieval use case. Maintain term labels, definitions, aliases and strict parent relations alongside the Python literal types. Schema checks verify that documentation covers the legal IDs; synchronize any static form options. Use the catalog validator for reference and cross-object rules. In pre-alpha development, migrate all source records and their consumers with each schema change. Retain research facts and human verification status in purely structural migrations. Technical details use flat source paths and six navigation groups generated from the same model definitions. The older reported work descriptors remain available for review during the next digest; fill scoped object facts for new research.

### Curate the reading taxonomy

The [research taxonomy](data/taxonomy/) defines ordered themes under each tab. Each tab or node may contain an optional Markdown `content` field. Keep research distinctions, evidence and editorial reasoning in that single body. Write concise natural English, and omit content when a title and member list suffice. Link to a catalog paper with `[Paper](paper:permanent-id)` or to a topic with `[Topic](topic:node-id)`. A link creates no topic membership. External links must be HTTPS; images must reference ordinary local files shipped from `site/` using site-relative paths such as `images/diagram.png`. Raw HTML is rendered as text. The offline build validates references and renders the article. Keep existing node IDs when moving or renaming nodes. Edit definitions in a structural editorial PR. Paper proposals may include existing node IDs in paper-level or dataset/benchmark-level `taxonomy` lists, with optional reasons and order. Benchmarks and datasets derive cross-direction membership when the same object belongs to more than one research direction.

Check the full catalog and derived taxonomy indexes. A maintainer confirms topic placement during paper review. An uncategorized work remains discoverable.

Never edit generated `README.md` or `dist/` directly. Change source data or templates and run `uv run cwm sync-readme` to regenerate README.md. `uv run cwm check` compares the generated README without modifying files. The site build renders the current documents in memory and replaces only its dedicated output directory; use an empty directory or a previous site generation. CI reports drift for all changes and permits deferred document synchronization for data-only changes, including paper membership additions. Never commit `dist/`.

Leave [data/news.yaml](data/news.yaml) unchanged by default. Reserve News for major announcements that every reader should see, such as a major research release or a substantial expansion of the collection. Routine paper additions belong in the feeds. Keep refactors, schema changes, automation, documentation, fixes and small interface updates in Git history. If in doubt, omit the entry.

Use this single file for public announcements. Each entry has a date, a complete sentence in `body` using inline Markdown (`**bold**`, `*italic*`, `` `code` ``, `[text](url)` or `[text](paper:<id>)`), a `kind` (`paper` for paper releases, `code`, `weights`, `data` or `benchmark` for separate resource releases, `feature` for site updates by default, `announcement` for project milestones) and optional `links` badges (`{kind: arxiv|code|project|data|weights|hf|blog|video|docs, url}` or `{paper: <id>}`). The build validates kinds, links and paper references. Write each announcement once in concise English, newest first. The build publishes these updates in the README and website and as `dist/news.json`. Git history records routine implementation and maintenance. Do not maintain a separate CHANGELOG or duplicate update document. For a verified paper-wide update that warrants News, an optional event such as `event: {id: example-training-release, paper: example, type: code_released}` creates a dated feed entry. Use an immutable event ID and the actual paper ID. Keep local research captures, reports, screenshots and archives outside the worktree.

The static frontend builds with Python, Jinja2, ruamel.yaml and Pydantic. Use `uv run cwm format --write` to format cards and `uv run cwm format` for a read-only check, optionally followed by specific filenames. Programmatic changes use `read_paper` and `write_paper` from `src/cwm/catalog/format_papers.py` to preserve comments and values. Python builds publish the tracked frontend bundles and need no npm compilation, database or model API. After changing frontend JavaScript or CSS, run `npm --prefix frontend ci` and `npm --prefix frontend run build`. Frontend CI rebuilds the bundles and license notices and checks that they match.

- `src/cwm/catalog/` loads, parses, validates and resolves source identities, controlled vocabularies, module coverage and editorial taxonomy; `src/cwm/publishing/` owns machine projections and rendering.
- `src/cwm/intake/` handles proposal preparation, submission, audit and enrichment. `src/cwm/maintenance/` discovers candidates and updates, tracks queues and usage, and invokes single-paper intake. `src/cwm/agents/` shares read-only tools and bounded Pydantic AI calls; `src/cwm/review/` owns independent review and human approval checks. Run maintenance commands with `uv run cwm` from the root.
- `site/identity.js` resolves identities and preferred publications; `site/query.js` contains the shared selector and sorting API, using the restricted parser in `site/expression.js`; `site/export-formats.js` produces data exports; `site/search-ui.js` holds presentation presets, URL and search UI settings.
- `site/app.js` coordinates history, selection and display state. Its browser modules use the shared catalog in `site/library.js`. `filters.js` and `columns.js` share field controls in `field-controls.js`. `taxonomy.js`, `trending.js` and `export-menu.js` handle the reading view, community metrics and downloads. `site/views.js` renders records, details and comparisons.
- `site/style.css` contains the library styles. Preserve the navy, white and pink identity, accessible status labels, keyboard operation and responsive layout.
- `templates/` defines site and repository document layouts. `site/fonts/` contains bundled fonts and licenses.

Preserve permanent paper URLs, display preferences and independent query/display state. Filters edit a draft selection using the shared field catalog and query AST, with same-field alternatives and same-object predicates. The technical groups expose queryable categorical values, booleans and numeric or date ranges from the field catalog. Free-text and deeper nested conditions remain available in the Query Bar. A retained Query expression is conjoined separately with facet predicates, even for the same collection. Edit that expression in the Query Bar to bind its predicates to the same object as a facet. Customize edits only the active Card, Table or Compare display preference. Update query documentation with interface changes. The deployed `index.json` links to field definitions and data exports.

## GitHub Actions and permissions

Both Quick Issue jobs run `cwm internal issue check` to verify the actor, labels and base revision. Quick Issue uses `cwm internal issue generate --issue FILE --artifact-dir DIR` in the read-only job. The write job runs `cwm internal issue submit --issue FILE --artifact-dir DIR --repository OWNER/REPO` after rechecking permissions and independently validating the artifact. Both accept a GitHub event or a plain issue JSON file.

Python and the GitHub CLI share the built-in `GITHUB_TOKEN` in the steps that need it. Jobs request their own permissions. Keep the repository default read-only and enable **Allow GitHub Actions to create and approve pull requests** for automated submissions and the metrics fallback. Workflows only create PRs. Keep fork runs read-only and never send them secrets.

Set one Actions secret, `LLM_API_KEY`, for model-backed intake and independent review. Check model availability, prices and provider spending limits before enabling runs. Review is enabled in `config/automation.yaml`. The repository owner is eligible on personal repositories. List additional maintainers in that file. Research uses a fresh session, a trusted main checkout and read-only tools. Only the separate publisher can write the report. The hourly abuse limit counts non-skipped review runs, including failures. If a large batch reaches the limit, request fresh reviews for incomplete PRs after the window clears.

Successful first-attempt Ready PR validation triggers **Automated paper review** from main. Main pushes never trigger paid reviews of open PRs. A stale CI base requires a fresh validation. GitHub can require **Approve workflows to run** for [CI on Actions-created PRs](https://docs.github.com/en/actions/concepts/security/github_token). This starts tests and does not approve the paper. GitHub can record this as attempt 2 and omit the downstream event. For approved same-repository bot PRs, a separate job requests review on main after strict validation. The workflow passes the CI run ID to `cwm internal pr-review start --approved-ci RUN_ID`. Main checks the original approval requirement, maintainer, CI and exact revision, and skips a revision with an existing review status. For recovery, use `/review` or dispatch a new review on main with the PR number. Re-running an old job cannot initiate a paid paper review.

Without branch rules, approval checks provide feedback and anyone with write access can bypass review. Require pull requests and dismiss stale approvals in GitHub settings if server-side enforcement is needed. The approval check also binds the automated paper review to the current head and base revisions. Review changes to workflows, tooling and policy before merging.

## GitHub Pages deployment

Select GitHub Actions as the Pages source. **Validate collection** runs on main pushes and manual dispatch. Only a passing main revision can call the deployment workflow. The site reports `published` for this build and `preview` locally. Publication describes deployment, not independent verification. Review history lives on each PR. After a successful push check on main, Actions regenerates README.md and commits only that file if it changed. Pages builds from the resulting main revision. PR checks never push README changes. Manual runs on main can opt in with `sync_readme`. Live checks skip synchronization and deployment. The bot needs permission to push to main. If branch rules block the push, run `uv run cwm sync-readme` and submit the generated change through a PR. After deployment, check the published llms.txt, index.json, fields.json, vocabularies.json and a linked paper record. Open the contribution Skill from the copied prompt and verify that it targets the intended repository.

### Daily metrics

[Record community metrics](.github/workflows/metrics.yml) runs the same `cwm metrics` command daily at 03:47 UTC or on manual dispatch. Each repository or arXiv ID has one UTC check time and a series of daily change points. Failed requests retain dated counts. Explicitly private repositories are removed. A complete outage fails without rewriting the file.

The collector has read-only access. A separate job updates only `data/metrics.json` using its previous blob SHA. Authentication and permission failures stop the update. Other write failures get one retry before a fallback PR. Resolve an existing fallback before retrying. A direct write explicitly dispatches **Validate collection** on main because token-authored pushes do not trigger push workflows.
