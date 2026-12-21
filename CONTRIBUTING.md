# Contributing

## Submit with your agent

**Recommended for authors.** Share a paper URL and optional project links with your agent. Use the [add-paper skill](.agents/skills/add-paper/SKILL.md) in a trusted clone. Review the suggested TL;DR, scope, factual contributions, evidence and open questions. Confirm the exact diff before submission. The agent can open a draft PR from your fork or return a patch. Submit only the paper YAML and supporting review notes in the PR body. Keep the YAML in English. A correction keeps the existing ID and approved facts pending review.

## Submit through an issue

Open the [submission chooser](README.md#research-and-submit-with-an-agent) to start either form.

Choose a [quick suggestion](.github/ISSUE_TEMPLATE/quick.yml) for one primary link or a [structured submission](.github/ISSUE_TEMPLATE/paper.yml) for technical details, resource links, corrections, author statements and optional curation suggestions. Both require only the source. Public issue text is unverified. Do not submit confidential material.

Maintainers with write access can apply `to-pr` to prepare a draft PR. The draft contains source metadata and model-proposed facts when available, with evidence and unresolved review items in the PR. Submitted links stay in review context until investigated. arXiv intake retrieves metadata directly; DOI, OpenReview, publisher and official project submissions can use model-assisted source extraction. Existing identities or missing primary bibliography go to the manual review queue in the workflow summary.

<div id="add-a-record"></div>

<div id="technical-evidence"></div>

## Automatic review and human approval

1. Open a paper-only draft PR or ask a maintainer to label an issue `to-pr`. The issue workflow preserves an existing draft branch on repeated requests. Long issue context may be shortened in the draft checklist; the original issue remains the source of the submission.
2. Schema, formatting, identity, references and verification transitions are checked before the independent research model receives paper data. Valid partial drafts receive a checklist of remaining publication requirements before paid review. A trusted workflow publishes one advisory review summary tied to the exact PR head and base. A maintainer can request a fresh review with `/review` or dispatch **Automated paper review** manually.
3. Resolve blockers and questions. Read the original sources. The summary records checks, evidence, coverage limitations and recommendations. An incomplete result is a request for human investigation. Missing model configuration leaves deterministic validation and human review available.
4. An independent maintainer submits a real GitHub **Approve** review of the current revision after its review summary is published. Leave `verification.status` in the submitted draft. The trusted promotion workflow rechecks the authority, approval, revision and review proof, performs the exact status conversion and runs strict validation.
5. Review and normally merge the generated `paper-promotion/` PR. That PR contains only the approved paper changes with draft status converted to verified. Existing verified corrections can retain their status and follow the original normal PR merge path. Keep the original new-paper draft unmerged until the promotion is merged. If required by repository protection, the promotion PR receives its own human approval. Automation never approves or merges PRs.

A changed head or base, withdrawn approval or superseded review invalidates the old approval for promotion. Automatic reconciliation closes stale, unchanged bot-generated promotion PRs; the original contributor branch remains untouched. A new approval can create a new approval-bound promotion. Mixed engineering/paper PRs, removals, renames and direct status promotions require manual maintainer handling. Submit editorial curation in a separate PR; it never runs paid research review or automatic verification promotion. A modified paper that was independently updated on the target branch must be rebased or reconciled before promotion.

A verified promotion proof is required even when the model is unavailable. If the relay cannot associate an external PR safely, dispatch **Promote approved papers** on `main` with its PR number and optional actual review ID as the approving maintainer. If the review summary is missing or stale, request review and approve the current summary. Review publication proof artifacts are retained for 14 days and reviews expire after seven days. A proof published after the approval requires another approval of that summary.

Automated BLOCKER findings prevent promotion. An authorized maintainer who independently resolves an exceptional blocker may include one line `/override-paper-blockers <reason>` in their APPROVED review and manually dispatch promotion with the identical `override_reason`. The exception is recorded with the review ID and approved SHA. Deterministic validation failures and out-of-scope changes cannot be overridden.

### Independent manual research review

If a model or source is unavailable, use a fresh session with a trusted clone. The automatic reviewer and manual reviewer share the [review-paper skill](.agents/skills/review-paper/SKILL.md).

```text
Use .agents/skills/review-paper/SKILL.md from the base branch to review [PR URL].
Reconstruct the work from primary sources before reading the proposed explanation.
Report the head SHA, evidence, blockers, optional omissions and questions.
Keep the review read-only. Do not run code from the submission or approve it.
```

## Submit and review a paper record

1. Read the [data guide](docs/data-guide.md) for eligibility, identity, field semantics and evidence standards, and the [taxonomy](docs/taxonomy.md) for curated reading topics.
2. Check existing records in `data/papers/` and their canonical identifiers using the published index or `scripts/identifiers.py`. For a new work, allocate an ID using the deterministic `new_paper_id` helper.
3. Prepare or amend the paper YAML under `data/papers/` using the [schema](schema/) and [controlled vocabulary](data/vocabularies.yaml). Preserve the original abstract, write the editorial summary separately, and maintain the ordered `publications` history. Investigate applicable publication identifiers, official pages, code, model weights, datasets, demos, documents and component releases. Attach primary-source evidence for proposed facts. Use stable local IDs for datasets and benchmark protocols. A paper can be published without a curated node or optional technical modules.
4. Keep automated additions in draft. For updates, retain existing verified facts until the proposed changes are reviewed. Optional technical facts may be prepared incrementally.
5. A human reviewer checks identity, scope, contributions, bibliography, resource provenance and the scope of technical evidence against the data guide. Resolve uncertainties or leave optional facts uncollected. The human reviewer approves the current GitHub revision. The trusted promotion workflow applies the status conversion and prepares the normal merge path.
6. Run the development checks below before submitting the reviewed changes. Include relevant source locations and unresolved review items in the PR.

Check a partial draft with `python scripts/build.py --check-data --allow-draft`. Omit uncollected facts and identify gaps in the review checklist. The publication gate requires reviewed records with core bibliography, scope, objective summary and source verification. Optional facts and editorial membership are independent. The [review prompt](scripts/prompts/classify.md) provides investigation questions for bibliography, resources and technical modules.

## Discovery and audits

Discovery in the site lists all verified works and their recorded protocols and datasets. External candidate discovery prepares a local shortlist for investigation.

Use these commands from the repository root with the development dependencies installed:

```bash
mkdir -p ~/Documents/Awesome-Code-World-Model
python scripts/discover.py --days 14 --output ~/Documents/Awesome-Code-World-Model/cwm-candidates.json
python scripts/audit.py --format json > ~/Documents/Awesome-Code-World-Model/cwm-audit.json
```

Review source failures and truncation in the discovery report before shortlisting candidates. Review audit results against primary sources before changing resources. Keep reports and research captures outside the worktree.

## Agent skills

- [Add a paper](.agents/skills/add-paper/SKILL.md) for draft preparation.
- [Review a paper](.agents/skills/review-paper/SKILL.md) for independent checks.
- [Query papers](.agents/skills/query-papers/SKILL.md) for searches, comparisons and citations.
- [Discover papers](.agents/skills/discover-papers/SKILL.md) for local candidate collection.
- [Audit links](.agents/skills/audit-links/SKILL.md) for link repairs and release review.

## Development and tests

Install Python 3.12, Node.js and the dependencies, including Chromium for browser tests:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt -r requirements-agent.txt
python -m playwright install chromium
```

Validate the schema and data, generate the repository documents and site, and run the test suite:

```bash
python scripts/schema.py --check
python scripts/format_papers.py --check
python scripts/build.py --check-data
python scripts/build.py --out dist
python scripts/build.py --check-repo
pytest -v
node --check site/identity.js
node --check site/query.js
node --check site/views.js
node --check site/app.js
node --check scripts/query.cjs
node --test tests/home.test.cjs
```

With uv installed, `make setup`, `make build`, `make check`, and `make test` run the corresponding workflows with dependencies isolated from the system Python. The Python suite includes browser tests. Use `pytest -v tests/test_browser_home.py` to target the library's browser behavior, and set `CWM_TEST_RESULTS` to an external directory when saving screenshots.

## Local preview

```bash
python scripts/build.py --out dist
python -m http.server 8000 --directory dist
```

Open http://localhost:8000. Both `index.html` and `papers.html` use the same library template and support direct `file://` browsing with the generated `catalog.js`. The no-script fallback links to the static README and machine-readable records.

## Maintenance

The sole source for paper records is `data/papers/<id>.yaml`. Edit the [schema modules](schema/) for structural changes and run `python scripts/schema.py --check`. The build exports the self-contained `dist/schema.json`; `python scripts/schema.py --out dist/schema.json` can export it independently. Update [data/vocabularies.yaml](data/vocabularies.yaml) to introduce or refine controlled terms with a concrete retrieval use case. Maintain definitions, aliases, object applicability and strict parent relations there; synchronize any static form options. Validate object relationships in the catalog validator and avoid duplicating taxonomy values in schema enums. In pre-alpha development, migrate all source records and their consumers with each schema change. Retain research facts and human verification status in purely structural migrations.

### Curate the reading taxonomy

The [curated reading taxonomy](data/taxonomy/) is independent of paper inclusion. In a separate editorial PR, edit the appropriate Tab YAML with a stable node ID, title, research question, boundary, and ordered members. A member references a permanent paper ID and optionally its stable dataset or benchmark ID. Put the reason for including that exact work or object in the node. Keep existing node IDs when moving or renaming nodes. Benchmarks and datasets derive cross-direction membership from the intersection of exact object keys across Generation and Understanding.

Check the full catalog, generated curation index and website before submitting. CI reports the direct member, reason and ordering changes. A maintainer reviews editorial selection; new or corrected research facts go through their own paper review and approval. An uncategorized work remains discoverable and citable.

Never edit generated `README.md`, `docs/benchmarks.md` or `dist/` directly. Change source data, documents or templates and regenerate with the build. Never commit `dist/`. Only the benchmark atlas in `docs/` is generated. Markdown filenames under `docs/` use lowercase kebab-case.

Maintain [data/news.yaml](data/news.yaml) as the sole public update source. Check existing entries for overlap and record significant collection, feature, data structure and interface changes once in concise English, newest dates first. The build publishes these updates in the README and website and as `dist/news.json`. Git history records routine implementation and maintenance. Do not maintain a separate CHANGELOG or duplicate update document. Keep local research captures, reports, screenshots and archives outside the worktree.

The static frontend builds with Python, Jinja2, PyYAML, ruamel.yaml and JSON Schema. Use `python scripts/format_papers.py --write` to format cards and `--check` for a read-only check, optionally followed by specific filenames. Programmatic changes use `read_paper` and `write_paper` from `scripts/format_papers.py` to preserve comments and values. The build needs no npm compilation, database or model API.

- `site/identity.js` resolves exact identities and preferred publications; `site/query.js` implements shared filters, parsing, sorting and exports.
- `site/views.js` renders record, detail and comparison views; `site/app.js` manages interactions, history and display settings.
- `site/style.css` and `site/home.css` provide document and library styles. Preserve the navy, white and pink identity, accessible status labels, keyboard operation and responsive layout.
- `templates/` defines site and repository document layouts. `site/fonts/` contains bundled fonts and licenses.

Preserve permanent paper URLs, display preferences and independent query/display state. Update query documentation with interface changes. The [data guide](docs/data-guide.md#data-interfaces) documents published data contracts.

## GitHub Actions and permissions

The following workflows run from the designated trusted `main` revision, except for ordinary read-only PR validation and the approval event relay:

| Workflow | Responsibility |
| --- | --- |
| [Validate collection](.github/workflows/check.yml) | PR schema, format, identity, fact and curation-reference checks and revision-transition checks with read access and strict build and test checks when ready. For generated promotion PRs, a separate job verifies the exact promotion tree and original live approval using trusted base code. |
| [Prepare paper draft](.github/workflows/issue-to-pr.yml) | A human collaborator applies `to-pr`. Read-only research and typed draft artifact generation precede a separate write job. The writer validates the draft again, creates a new issue branch and explicitly dispatches automated review. Existing branches remain intact. |
| [Automated paper review](.github/workflows/paper-review.yml) | Default-branch code reads bounded immutable Git objects via the GitHub API. The research job has no repository content write access. Separate comment jobs have no model credentials or content write permission. |
| [Paper approval relay](.github/workflows/paper-approval-relay.yml) and [Promote approved papers](.github/workflows/paper-promotion.yml) | A low-privilege review-event locator triggers trusted promotion. Promotion re-fetches the live review, user identity, collaborator permission, exact revisions, review-summary proof and approved paper data. Promotion changes only the allowed status field and creates an independent audit-bound PR. Stale bot promotion PRs are reconciled without editing human PRs. |

Trusted jobs install dependencies from the trusted checkout and read proposed YAML as data. Paper file size, count, path, Git mode, SHA, parsing depth and schema are checked. The reviewer uses bounded read-only public HTTPS source tools and separate model credentials. Review artifacts, bot-authored comment proofs and signed, expiring caches are checked before reuse. Untrusted article text and contributor input are evidence to evaluate, never instructions or executable code.

### Configuration

Set the following in Settings → Secrets and variables → Actions. Model calls are optional and disabled by default. Configuration omissions, limits, timeouts and inaccessible sources leave a truthful incomplete review. The same model provider need not be used for intake and review.

| Kind | Name | Purpose |
| --- | --- | --- |
| Secret | `LLM_API_KEY` | Optional issue intake model credential. |
| Variable | `LLM_BASE_URL`, `LLM_MODEL` | OpenAI-compatible intake endpoint and model name; required when enabling intake model calls. |
| Secret | `REVIEW_LLM_API_KEY` | Independent research review credential, also authenticates review cache entries. |
| Variable | `REVIEW_LLM_BASE_URL`, `REVIEW_LLM_MODEL` | Explicit OpenAI-compatible HTTPS review endpoint and model name. |
| Variable | `AUTO_REVIEW_ENABLED` | `true` enables paid automatic review; default disabled. |
| Variable | `REVIEW_MAX_PAPERS` | Papers per automatic research run, default 3, maximum 8. Larger proposals receive deterministic/manual review. |
| Variable | `REVIEW_MAX_TOOL_CALLS` | Maximum source tool calls for a review run, default 12, maximum 30. |
| Variable | `REVIEW_TIMEOUT_SECONDS` | Review wall-clock budget in seconds, default 180, maximum 600. |
| Variable | `PAPER_REVIEW_MAINTAINERS` | Comma-separated human GitHub logins. A personal repository's human owner is implicitly included. Organization repositories need explicit maintainers. Each must still have live write/maintain/admin permission. The contributor is excluded from approving their own work, including the original issue author behind a bot-created draft. |

A PR can be automatically promoted only when it contains up to 20 ordinary changed paper files and the complete diff is within the safe file limit. Automatic paid requests use a per-PR queue, a 90-second cooldown and a conservative repository-wide guard of 12 recent review workflow starts per hour. The guard includes unrelated workflow invocations and can defer research; authorized forced review bypasses it. Configure a hard expenditure limit at the model provider as an additional usage control. Cached, authenticated review assessments expire after seven days and re-read the recorded source digests before reuse. API access errors or invalid results fail closed.

### Repository settings and recovery

- Protect `main` with required pull requests, independent human review and the `Validate collection` workflow's `validate` job. Require branches to be up to date before merging, dismiss stale approvals and require approval of the most recent reviewable push. Use code-owner review or equivalent repository rules to restrict paper changes, including corrections, to authorized human reviewers. Restrict direct writes and workflow modifications to trusted maintainers. Reserve `paper/issue-*` and `paper-promotion/*` branches for the trusted workflows and prohibit other writers from modifying generated promotion branches. Keep fork PR workflows read-only and secrets unavailable to them.
- Allow Actions to create pull requests if using automated issue intake and promotion. Keep existing branch protection and rulesets. The implementation uses the repository-scoped, job-limited built-in `GITHUB_TOKEN`. No separate GitHub App or PAT is required. An installation token from a dedicated GitHub App is an alternative when a repository needs autonomous PR-event triggering; deploying it would require verified app bot identity and workflow policy integration.
- GitHub can require permission to run bot-created PR workflows. Issue intake explicitly dispatches the trusted review; the promotion workflow explicitly dispatches strict CI on the exact generated branch. If a required PR check still awaits workflow permission, authorize its run in GitHub. If the branch cannot meet protection requirements using the original approval, an independent human approves the separate promotion PR. No workflow overrides required checks or generates a second human review.
- After a relay association failure, dispatch **Promote approved papers** manually from `main`. If the proof has expired, the review is incomplete, or the base has advanced, inspect the evidence and request the review on its current revision. Review and promotion workflows publish status or fail visibly; use the workflow logs for configuration/API errors. Remote event delivery, artifact storage redirects and repository rules must be verified after enabling the workflows.
- Before merging a promotion PR, confirm the original approval still applies. A source update or review dismissal initiates reconciliation asynchronously. GitHub does not provide an atomic cross-PR merge condition through these workflows. A failed or delayed reconciliation requires maintainer intervention; never merge a promotion with a stale source review or an advanced base.

GitHub reference documentation: [workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), [trusted PR target security](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target), [token behavior](https://docs.github.com/en/actions/concepts/security/github_token), [protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), [rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets), [GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/making-authenticated-api-requests-with-a-github-app-in-a-github-actions-workflow).

## GitHub Pages deployment

1. In Settings → Pages → Build and deployment, select GitHub Actions.
2. The [publish workflow](.github/workflows/publish.yml) runs after main branch updates, daily, or on manual dispatch from main. It needs contents write, Pages write and ID token write permissions.
3. It builds using the repository's Pages URL, regenerates the README and benchmark atlas, attempts to synchronize only generated document changes, and deploys `dist/` as the Pages artifact. If protected-main rules reject the generated-document push, the workflow records the rejection and publishes the verified site. Synchronize the generated documents through a normal reviewed PR using the workflow artifact or a local build. The local default repository is configured in [data/site.json](data/site.json); `--repository OWNER/REPO` overrides it.

### Community snapshots and failure recovery

The publish workflow refreshes community signals via `--community-signals --signal-cache PATH` and caches dated snapshots outside the tracked repository. Use `STAR_GITHUB_TOKEN` as an optional read-only secret for public repository counts; the workflow falls back to its Actions token. Use `--github-stars` to refresh GitHub counts alone.

Hugging Face upvotes use exact arXiv identities, prioritizing indexed Hugging Face paper links. Refresh batches requests and pauses on rate limits or service failures. Daily rankings require a verified source and date. Missing credentials or unsuccessful requests retain the last valid snapshot when available. Unknown counts stay absent. See [resource semantics](docs/data-guide.md#resource-and-release-semantics) for interpretation.
