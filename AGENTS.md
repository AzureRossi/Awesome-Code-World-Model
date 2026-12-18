# Repository maintenance

- The sole paper source is data/papers/<id>.yaml. Follow schema/paper.schema.json and data/taxonomy.json.
- Verify objective metadata, classification, contribution type and resource provenance against primary sources.
- Keep uncertain fields in a draft. Only a human-reviewed record may transition from draft to verified.
- Never edit the generated README.md, docs/BENCHMARKS.md or dist/ directly. Change sources or templates instead.
- Never commit dist/; publish.yml regenerates the repository documents and deploys the static site.
- When changing taxonomy categories, synchronize .github/ISSUE_TEMPLATE/paper.yml if applicable.
- Announce major collection updates in data/news.json.
- Research capture logs live on archive/research-logs; new local discovery and audit reports stay outside tracked data.

## Commands

Install requirements.txt, requirements-dev.txt and requirements-agent.txt for development. Install Chromium with python -m playwright install chromium.

- python scripts/build.py --check-data
- python scripts/build.py --out dist
- pytest -v

Run node --check site/app.js and node --test tests/home.test.cjs after frontend changes.

## Local skills

- .agents/skills/query-papers/SKILL.md — search, comparison and citations
- .agents/skills/add-paper/SKILL.md — prepare and verify a paper record
- .agents/skills/discover-papers/SKILL.md — local candidate discovery
- .agents/skills/audit-links/SKILL.md — link audit and resource review
