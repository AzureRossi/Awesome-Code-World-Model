# Local preview and GitHub Pages

The build uses Python, Jinja2, PyYAML and JSON Schema. The static frontend runs without an npm build, database or model API.

## Preview locally

```bash
pip install -r requirements.txt
python scripts/build.py --out dist
python -m http.server 8000 --directory dist
```

Open `http://localhost:8000` to browse the catalog. `papers.html` provides the same list. Both static HTML files can also be opened directly from `dist/`; the browser uses the local `catalog.js` for searches and comparisons. See [frontend maintenance](FRONTEND.md).

## Publish

1. In repository Settings → Pages → Build and deployment, select GitHub Actions.
2. The Publish research website workflow builds after main branch updates, on its daily schedule, and on manual dispatch.
3. The workflow regenerates README.md and docs/BENCHMARKS.md, commits the generated document changes if needed, and deploys dist/. The build uses the correct repository and Pages links. The default local repository comes from `data/site.json`; `--repository OWNER/REPO` can override it.
4. Community signals refresh via `--community-signals --signal-cache PATH`. The published JSON includes repository stars with source and check time. Explicit official code repository roles determine the official ranking. Papers with unresolved repository roles retain the legacy maximum-associated-repository ranking. Upvotes are refreshed through the Hugging Face papers API using exact arXiv identities, prioritizing indexed Hugging Face paper links. Refresh uses small request batches and pauses on rate limits and service failure. Daily rankings require a verified ranking source and date.
5. The workflow caches dated snapshots outside the tracked repository. Missing credentials or unsuccessful requests retain the last valid snapshot when present. Unknown counts stay absent. `STAR_GITHUB_TOKEN` is an optional read-only secret for public repository counts; the workflow defaults to its GitHub Actions token. `--github-stars` remains compatible for GitHub-only refreshes.

## Maintenance

Formal paper metadata belongs in `data/papers/<id>.yaml`, taxonomy definitions in `data/taxonomy.json`, and announcements in `data/news.json`. CI checks data, tests and the browser frontend.

Use the local [discovery and audit workflow](CRAWLER_HANDOFF.md) to review sources. Maintainers with write permission can apply the `to-pr` label to a paper submission to draft an arXiv record. `LLM_API_KEY` and optional `LLM_BASE_URL` and `LLM_MODEL` configure the fact checker. A failed or unavailable model leaves a bibliography draft for human review. Other sources, unavailable metadata and existing-record corrections receive manual review checklists. Enable GitHub Actions pull request creation for the draft workflow.

Local source caches and audit reports stay outside the published catalog. Historical research logs are archived on `archive/research-logs`.
