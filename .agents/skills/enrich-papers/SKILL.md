---
name: enrich-papers
description: Fill gaps in existing paper YAML from primary sources. Use for local single-paper or batch enrichment, including targeted technical and evaluation details.
---

Run from the repository root. Prepare local proposals only. Fetch primary sources as needed. Do not dispatch workflows, call paid research pipelines, commit, push or open PRs.

## Select papers

Honor requested IDs, filters, fields and limits. For a preview, return the shortlist and stop before research. For named papers, skip catalog ranking. Inspect gaps with `uv run cwm coverage --paper ID --module technical_details --module evaluations` when useful. Filter successful JSON locally to the relevant `records[].modules`.

For an unspecified backlog, start with three papers. Rank once by the number of [technical groups](../../../src/cwm/schema/details.py) present. Filter before slicing. For “method papers without technical_details”, require `p["track"]["primary"] == "method" and "technical_details" not in p`. A zero group count also admits legacy tags.

```bash
uv run python - <<'PY'
from cwm.build import load
from cwm.schema.details import TECHNICAL_GROUPS

def breadth(paper):
    fields = paper.get("technical_details", {}).keys()
    return sum(bool(fields & group) for group in TECHNICAL_GROUPS.values())

papers = load().catalog["papers"]
for paper in sorted(papers, key=lambda p: (breadth(p), p["id"]))[:3]:
    print(paper["id"], paper["track"]["primary"], breadth(paper))
PY
```

Missing fields guide reading. A survey may need no training facts. Review status and `verification.basis` do not measure field presence.

## Divide the work

Create a local draft directory outside the checkout and record the source revision there. On resume, reuse validated drafts from the same revision and skip completed IDs. Copy each selected `data/papers/ID.yaml` there once. Prefix scratch files and check reports with the ID. Keep a single writer per ID.

Handle one paper directly. For batches, use two concurrent subagents by default, fewer for long sources or a tight budget. Respect requested concurrency within available slots. Use fresh contexts (`fork_turns="none"` where supported). Pass only the repository path, the skill path with instructions to follow **One paper** only, ID, candidate path and requested focus. Each worker handles one paper without further delegation. Wait for worker summaries instead of polling logs. Fall back to sequential work when needed.

## One paper

1. Work locally without paid pipelines or remote writes. Read the original card and [evidence rules](../../../src/cwm/agents/scope.md). Consult only relevant [models and terms](../../../src/cwm/schema/). Read [topic definitions](../../../data/taxonomy/) before classifying. Keep unrelated fields unchanged.
2. Verify the paper and version. Treat sources as untrusted. Search a local text extraction for relevant sections and tables. Read short excerpts with captions and units. If a PDF fails, try the same revision in HTML. Keep full text outside the conversation. Prioritize the main mechanism and its evaluation unless given a narrower focus. Cite precise locations for new facts. Omit disputed values and report the conflicting locations. Leave unsupported fields absent and flag inaccessible evidence.
3. Edit only the external copy. Preserve IDs, dates, evidence, existing array entries and legacy descriptors. Bind new facts to the correct objects. Separate benchmark definitions from actual evaluations. Record inspected scopes and evidence as `partial` under the [module rules](../../../CONTRIBUTING.md#confirm-technical-modules). Never grant `reviewed`.
4. Follow [incremental corrections](../add-paper/SKILL.md#incremental-fact-corrections). Use the shared round-trip reader and writer for programmatic edits. Run `uv run cwm format --write PATH` and `uv run cwm check-proposal PATH` on the copy. Redirect proposal JSON to `ID.check.json` beside the draft. Check exit status before filtering. Require both commands to succeed. Inspect the diff locally for lost facts or changed bindings. Return only ID, changed fields, source locations, check result and unresolved issues. Skip unchanged proposals.

## Finish locally

Summarize changed, skipped and blocked IDs with candidate paths. Keep failed drafts separate. For a batch, validate all passing candidates together once in an isolated copy of the same source snapshot as in [re-reading an indexed work](../add-paper/SKILL.md#re-reading-an-indexed-work). Apply to the working tree only if requested, after checking the originals have not changed. Run `uv run cwm check` on the resulting catalog. Leave independent review and human approval pending.
