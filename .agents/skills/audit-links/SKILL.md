---
name: audit-links
description: Identify broken paper resources and opportunities to add newly released code.
---

## Inputs and outputs

Audit the existing paper catalog and produce a link-status report, overdue-code candidates and evidence-backed repair proposals.

## Workflow

From the repository root, run:

```bash
mkdir -p ~/Documents/Awesome-Code-World-Model
python scripts/audit.py > ~/Documents/Awesome-Code-World-Model/cwm-audit.md
python scripts/audit.py --format json > ~/Documents/Awesome-Code-World-Model/cwm-audit.json
```

The audit validates the source catalog before requesting links and reports any skipped drafts. Audit findings describe reviewed works. Distinguish HTTP responses (including 404s and redirects), timeouts and connection failures. Overdue-code candidates lack a code URL and were last checked more than 60 days ago. An unchecked-code candidate has no recorded resource check. Inspect official project or repository sources before drawing a conclusion about release status, and retry transient failures.

For each supported repair, prepare a targeted paper draft with updated URLs, provenance, review date and caveats. Use the [data guide](../../../docs/data-guide.md#resource-and-release-semantics) to interpret reachability, release coverage and access. Verify newly released components or datasets at the actual artifact source. Preserve verified historical facts and route uncertain or conflicting changes through [add-paper](../add-paper/SKILL.md).

Format changed cards by passing their paths to `python scripts/format_papers.py --write` and run `python scripts/build.py --check-data --allow-draft` and prepare the independent review summary. Keep the published verified revision until trusted promotion and normal merge. Announce significant public updates in `data/news.yaml` following the [maintenance rules](../../../CONTRIBUTING.md#maintenance). Routine repairs belong in Git history.

## Completion

Deliver the external report, verified repair proposals, unresolved URLs and review candidates. Keep reports outside tracked files; reviewed source changes must pass the catalog check.
