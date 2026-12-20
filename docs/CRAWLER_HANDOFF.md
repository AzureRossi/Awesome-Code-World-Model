# Local paper discovery and audits

## Discover candidates

```bash
python scripts/discover.py --days 14
python scripts/discover.py --skip-github --output /tmp/cwm-candidates.json
python scripts/discover.py --fixture tests/fixtures/arxiv.xml
```

- arXiv Atom searches paginate by first submission date. GitHub searches paginate public repositories.
- Check stable identifiers, normalized title candidates and source URLs during deduplication. Repository creation dates and paper publication dates are recorded independently.
- Candidate JSON reports contain source health, returned counts, truncation indicators and low-confidence ranking suggestions.
- Select high-relevance candidates using primary evidence and the [taxonomy](TAXONOMY.md). Formal records follow `schema/paper.schema.json` and pass `python scripts/build.py --check-data`.
- Discovery leaves the formal collection intact. Keep candidate reports outside tracked data.

## Draft a submission

When a maintainer with write access applies `to-pr`, `issue_to_pr.py` retrieves arXiv metadata and optionally uses a read-only model to propose classification and technical facts. It generates a draft YAML record and evidence checklist, including unverified submitter context. The draft requires human approval before publication. Non-arXiv sources, missing metadata and corrections to existing records receive manual review checklists in the workflow summary. The review prompt is available in `scripts/prompts/classify.md`.

## Audit resources

```bash
python scripts/audit.py
python scripts/audit.py --format json
```

The report distinguishes HTTP responses, timeouts and connection failures. Papers lacking a code link more than 60 days after their resource verification date become manual-review candidates. Check official release evidence before changing a resource record after a 404 or connectivity failure. Update the resource verification date when reviewing a change.
