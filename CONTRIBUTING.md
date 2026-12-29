# Contributing

- **Suggest a paper** with [one public link](https://github.com/AzureRossi/Awesome-Code-World-Model/issues/new?template=quick.yml).
- **Add or correct a record** with the [add-paper skill](.agents/skills/add-paper/SKILL.md) or [edit the YAML](#submit-and-review-a-paper-record).
- **Change the code** by following [Development and tests](#development-and-tests). Keep engineering and paper changes in separate PRs.

## Submit through an issue

Open **Quick paper suggestion** with the primary source URL or arXiv ID. The form adds `paper`. A maintainer adds `to-pr` once to authorize intake, CI and automated review. Final approval stays independent. For other feedback, choose **Bug report** or **Feature request**.

Check the bot's comment for a PR or follow-up instructions. A bibliography-only draft still needs research. Before retrying, look for an existing PR or `paper/issue-<number>` branch. Reapplying `to-pr` can incur model charges.

## Submit with your agent

Give [add-paper](.agents/skills/add-paper/SKILL.md) a primary source. Confirm the facts, citations, open questions and suggested topics before submitting the diff from your fork. Use a draft PR while evidence is incomplete.

<div id="add-a-record"></div>

## Submit and review a paper record

1. Read the [research scope](src/cwm/agents/scope.md), [topic definitions](data/taxonomy/) and [controlled terms](src/cwm/schema/terms/). Check all publication versions for duplicates. For a new arXiv, DOI or OpenReview record, run `uv run cwm identify SOURCE --title TITLE`.
   Cite the passage that shows why a new paper fits. For a standalone component, explain its specific use and whether that use has been tested.
2. Edit `data/papers/<id>.yaml`. Preserve the ID, filename, first public date and existing evidence. Verify claims and forward relations against primary sources. Choose one primary track when supported and leave uncertain classifications open.
3. Propose existing topic IDs on the paper or the relevant dataset or benchmark. Include reasons where useful. Submit structural taxonomy edits separately.
4. Format and validate the record. Replace `ID` with the permanent ID.

```bash
uv run cwm format --write data/papers/ID.yaml
uv run cwm check
```

If either README is out of date, run `uv run cwm sync-readme` locally and repeat the check. For paper-only PRs, commit just the YAML files you changed in `data/papers/`. The [validation workflow](.github/workflows/check.yml) updates both READMEs on `main` after merge.

Use `uv run cwm check --allow-draft` for incomplete proposals. The final revision must pass strict checks.

<div id="technical-evidence"></div>

## Incremental technical facts

Use [field definitions](src/cwm/schema/) to identify missing evidence. Copy the existing YAML outside the worktree, update only the facts you checked and inspect the proposed diff before submission.

```bash
uv run cwm coverage --paper worldrender --module technical_details --module evaluations
uv run cwm check-proposal ~/Documents/Awesome-Code-World-Model/worldrender.yaml
```

Field presence and review coverage are separate. Memory belongs to `technical_details`. An absent field leaves the question open.

## Automatic review and human approval

1. Mark a complete PR ready. After CI passes, **Automated paper review** checks each paper against primary sources from trusted main. Approve external fork runs after inspecting the diff. If automatic review is missing or incomplete, a maintainer can comment `/review` to request fresh research.
   Check **Collection scope** for each paper. Exclusions count as P0. A missing or uncertain assessment blocks approval.
2. Resolve P0 identity, eligibility or data-loss issues and P1 factual or evidence errors. P2 suggestions are optional. Update the same PR and wait for **Review passed** on the final revision.
3. An independent maintainer with write access checks the sources, module list and diff before selecting **Approve**. The PR author and original issue author cannot approve. Each paper needs its own primary citation with ID, URL and location.
4. Merge manually after **Ready to merge manually** confirms strict CI, automated review and independent approval for the current head. A new head requires fresh CI and approval.

For paper-only PRs, unrelated changes on main do not require a branch update or new approval. Research is reusable only while its inputs match. The approval check and review queue validate the proposed catalog against current main. CI checks the combined catalog again after merge.

From a trusted checkout of current main, list open paper PRs with `GITHUB_TOKEN="$(gh auth token)" uv run cwm review-queue --repository AzureRossi/Awesome-Code-World-Model`. The read-only JSON lists the contributor, paper paths, revisions and next step. Inspect the evidence and requested scopes for each `awaiting-approval` entry.

### Confirm technical modules

Review `bibliography`, `classification`, `resources`, `technical_details` and `evaluations` separately. Record the inspected scope and evidence for `partial` coverage. Only independent human approval confirms explicitly requested `reviewed` scopes. Renew evidence or reduce coverage when facts change. Benchmark results belong to evaluations.

### Independent manual research review

Use [review-paper](.agents/skills/review-paper/SKILL.md) in a fresh trusted base checkout. Verify each changed paper independently, report limitations and resolve substantive disagreements. Treat PR files as data. Never execute PR code with secrets.

## Development and tests

Use uv, Python 3.12 and Node.js 22 in a trusted editable checkout. Run commands from the repository root.

```bash
uv sync --locked --all-groups
uv run --all-groups playwright install chromium
```

Run the full offline checks before submission. Use `--reuse-site` only immediately after a successful validation build.

```bash
uv run cwm schema
uv run cwm format
uv run cwm sync-readme
uv run ruff check
uv run ruff format --check
uv run cwm internal validate
uv run --all-groups pytest -v --reuse-site
```

After frontend changes, rebuild and include the tracked bundles and license notices.

```bash
npm --prefix frontend ci
npm --prefix frontend run build
for file in site/*.js; do node --check "$file" || exit 1; done
node --test --test-concurrency=1 tests/home.test.cjs tests/query-editor.test.mjs
```

- Use `uv run cwm review --base BASE_SHA` for an offline checklist and `uv run cwm internal check-transitions --base BASE_SHA` for transition checks.
- Update `pyproject.toml` and `uv.lock` together. Core supports validation and publishing. Model research and PDF processing require the agent group.
- Run public source checks with `uv run --all-groups pytest --live -vs tests/test_live.py`. Adding `--llm` incurs charges and requires explicit authorization.
- For JSON diagnostics, check the command exit status before reading output. Invalid arguments may produce no JSON.

## Local preview

Run `uv run cwm preview` and open <http://127.0.0.1:8000>. For frontend changes, install dependencies with `npm --prefix frontend ci`, then use `uv run cwm preview --watch` and refresh after each rebuild.

## Commit messages

Use Conventional Commits for human and interactive agent work. Choose the type by the change, for example `fix(search): preserve filters when switching views`. Mark breaking changes with `!` and explain the migration.

## Automated titles

Reserve `bot(scope)` for automated workflows. Match the PR and commit titles, including drafts. Use `discovery` for new papers, `maintenance` for updates, `intake` for Quick Issues, `metrics` for counts and `docs` for README synchronization.

## Agent skills

[Add a paper](.agents/skills/add-paper/SKILL.md) · [Enrich papers](.agents/skills/enrich-papers/SKILL.md) · [Review a paper](.agents/skills/review-paper/SKILL.md) · [Query papers](.agents/skills/query-papers/SKILL.md) · [Discover papers](.agents/skills/discover-papers/SKILL.md) · [Audit links](.agents/skills/audit-links/SKILL.md)

## Maintenance

- **Sources.** Keep paper facts in `data/papers/<id>.yaml`. Use the [shared formatter](src/cwm/catalog/format_papers.py) for programmatic edits. Keep research files, reports and archives outside the worktree.
- **Schema.** Update [source models](src/cwm/schema/), controlled terms, forms, affected records and consumers together. Preserve facts and verification status during structural migrations. The build exports paper and taxonomy schemas.
- **Generated files.** Edit source data or templates and run `uv run cwm sync-readme`. Never hand-edit `README.md`, `README.zh-CN.md` or `dist/`. Both languages share the paper lists in `templates/README.md.j2`. Add Chinese prose and translations in `templates/README.zh-CN.md.j2`. New topic names and announcements appear in English until translated. Build the site separately with `uv run cwm build --out dist`. Never commit `dist/`.
- **News.** Reserve [data/news.yaml](data/news.yaml) for major announcements relevant to every reader. Write one concise English entry, newest first. Routine additions appear in feeds. Keep other changes in Git history and never create a separate changelog.

### Curate the reading taxonomy

Keep stable node IDs in [data/taxonomy/](data/taxonomy/). Use optional Markdown `content` for editorial context. Link with `[Paper](paper:permanent-id)` or `[Topic](topic:node-id)`. Only explicit YAML membership assigns a topic. Use HTTPS for external links and site-relative paths for local images. Check the full catalog after edits.

## Discovery and audits

Use [discover-papers](.agents/skills/discover-papers/SKILL.md) for open-ended research and [audit-links](.agents/skills/audit-links/SKILL.md) to verify resources.

### Scheduled maintenance

Daily screens new arXiv candidates. Weekly checks existing records for publication and resource changes. Verify each lead against primary sources. New papers may open as drafts. Updates require strict validation.

Review the [automation policy](config/automation.yaml) and [model settings](config/agents.yaml). Investigation limits count started work and do not cap spending. Screening and PR reviews are billed separately. Obtain authorization before dispatching Daily or Weekly or running paid or write steps locally. Use `--dry-run` for an offline preview.

Estimate monthly spend from the provider bill and the per-stage usage in Actions. Count screening, discovery, existing-paper research, issue intake and reviews separately. Include retries and cache charges. Compare the number of useful proposals with the number of investigations, manual cases and PRs awaiting review before raising a limit. Metadata-only updates can create PRs without consuming a research slot.

For a known arXiv v1, the first submission date already determines the revision date. Keep missing abstracts, new versions and publication leads eligible for investigation.

Initialize a new queue once with **Catalog maintenance** → **initialize** and an empty checkpoint field. Keep runtime checkpoints outside Git.

The first writable open runs Alembic on the queue’s SQLite connection. It adopts older checkpoints in one transaction, normalizes conference, activity and priority data, preserves unresolved follow-ups and drops the historical `calls` table. Keep the original artifact if you need old estimates or want to roll back. Rejected records still prevent repeat screening. Status and dry runs leave existing checkpoints unchanged.

SQLAlchemy maps `state` and `work` in [models.py](src/cwm/maintenance/models.py). Keep the session on the calling thread. Commit each claim before network I/O and each outcome independently. Use SQLAlchemy expressions for atomic updates and ranking. Assign a new JSON value when changing a stored document so the session detects the change.

Alembic tracks revisions in `alembic_version`. The legacy SQLite `user_version` stays at 2 to prevent older clients from opening the queue. For schema changes, run `uv run alembic revision -m "describe the change"`, implement the new revision under `src/cwm/maintenance/migrations/versions/` and check `uv run alembic heads` for a single head. Test upgrades on a disposable checkpoint copy outside Git using `uv run cwm internal maintain initialize --state-dir DIR`. Never edit a released revision.

SQLite checkpoints follow the repository’s Actions artifact retention setting. Use public data only. Keep an external backup before extended pauses. A provider refusal stops processing. Inspect the logs and provider usage before dispatching `retry`, which requeues failed or interrupted candidates, including legacy `waiting` records. Manual cases require individual review. Recovery skips only read-only inspections when state is missing. The checkpoint input accepts a previous run ID only. For other missing checkpoints, inspect prior work before selecting the last valid run ID.

## GitHub Actions and permissions

Install the submission GitHub App on the catalog repository with write access to contents and pull requests. Set the repository variable `CWM_APP_CLIENT_ID` and secret `CWM_APP_PRIVATE_KEY`. Set `review.submission_app` to the App slug without `[bot]`. Only the publication jobs mint the submission token. Research jobs use `LLM_API_KEY`.

Privileged jobs use trusted base code. Keep fork runs read-only and never expose secrets. Separate research from publication. A maintainer can request a fresh review after the hourly limit clears. Re-running an old job cannot initiate paid review.

Set `LOGFIRE_TOKEN` to enable configured tracing. With the current settings, tracing can send prompts, paper text, tool arguments and model replies to the tracing project. Set `logfire.include_content` to `false` to disable content capture. Use only public data and restrict access.

## Repository identity

[CITATION.cff](CITATION.cff) defines upstream identity. Use `cwm build --repository owner/name` to select deployment links. Local remotes do not change generated citations.

## GitHub Pages deployment

Only validated main revisions publish. PR checks never push README changes. If branch rules block synchronization, submit the regenerated README through a PR. Check published feeds, metadata and a paper link after deployment.

### Website analytics

We use Umami Cloud to understand which papers and features readers use. We count page loads, referring origins, paper and topic opens, resource clicks, paper BibTeX copies, comparisons and Trending interactions. Events can include public paper or topic IDs, resource types and comparison sizes. For searches we send only the number of results after a pause, including zero.

We exclude search terms, query expressions, URL parameters, referring paths and clipboard contents. We skip analytics when Global Privacy Control or Do Not Track is enabled. Session replay is disabled.

Only published builds on the configured Pages URL load the tracker. Previews work offline.

### Daily metrics

[Record community metrics](.github/workflows/metrics.yml) refreshes counts daily. Use only `uv run cwm metrics` for local refreshes. Failed requests retain dated counts. Resolve an existing fallback PR before retrying.
