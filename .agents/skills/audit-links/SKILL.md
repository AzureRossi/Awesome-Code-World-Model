---
name: audit-links
description: Identify broken paper resources and opportunities to add newly released code.
---

## Inputs and outputs

Audit the existing paper catalog and produce a link-status report, overdue-code candidates and evidence-backed repair proposals.

## Workflow

Use [scheduled maintenance](../../../CONTRIBUTING.md#scheduled-maintenance) for release leads. A changed URL or inaccessible page alone cannot establish release or withdrawal.

From the repository root, run:

```bash
mkdir -p ~/Documents/Awesome-Code-World-Model
uv run cwm audit --format json > ~/Documents/Awesome-Code-World-Model/cwm-audit.json
```

For Markdown, omit `--format json` and choose a .md output path instead. Run the audit once per snapshot. The audit validates the source catalog before requesting links and stops on invalid records. Use the approved checkout for scheduled audits. Distinguish HTTP responses (including 404s and redirects), timeouts and connection failures. Overdue-code candidates lack a code URL and were last checked more than 60 days ago. An unchecked-code candidate has no recorded resource check. Inspect official project or repository sources before drawing a conclusion about release status, and retry transient failures.

For each supported repair, prepare a targeted paper draft with updated URLs, provenance, review date and caveats. Use the [field definitions](../../../src/cwm/schema/) and [controlled resource terms](../../../src/cwm/schema/terms/resources.py) to interpret reachability, release coverage and access. Verify newly released components or datasets at the actual artifact source. Preserve verified historical facts and route uncertain or conflicting changes through [add-paper](../add-paper/SKILL.md).

If audited resources affect reviewed coverage, refresh the applicable module scope and evidence as partial. Use the [incremental workflow](../../../CONTRIBUTING.md#incremental-technical-facts) to inspect and validate corrections. Format changed cards by passing their paths to `uv run cwm format --write` and run `uv run cwm check --allow-draft` and prepare the independent review summary. Keep the published revision until independent approval and manual merge. Keep link repairs in Git history. Follow the [maintenance rules](../../../CONTRIBUTING.md#maintenance) for exceptional announcements.

## Completion

Deliver the external report, verified repair proposals, unresolved URLs and review candidates. Keep reports outside tracked files; reviewed source changes must pass the catalog check.
