---
name: discover-papers
description: Discover recent candidate papers locally and shortlist them for maintainers.
---

## Inputs and outputs

Accept a date window and optional research focus. Produce an external JSON report and a shortlist for human selection. External candidate discovery leaves the verified Discovery collection and curated Taxonomy intact.

## Workflow

From the repository root, run:

```bash
mkdir -p ~/Documents/Awesome-Code-World-Model
python scripts/discover.py --days 14 --output ~/Documents/Awesome-Code-World-Model/cwm-candidates.json
python scripts/discover.py --days 14 --skip-github --output ~/Documents/Awesome-Code-World-Model/cwm-arxiv.json
python scripts/discover.py --fixture tests/fixtures/arxiv.xml
```

Discovery validates the source catalog before querying external services. Existing draft identities are reserved and counted separately from verified works. arXiv Atom searches paginate by first submission date; GitHub searches paginate public repositories. Inspect the report's source health, returned counts, truncation indicators and low-confidence ranking suggestions. Report partial coverage on service errors or truncation; use the arXiv-only option when GitHub is unavailable. The fixture exercises the offline parser.

Filter broad-search false positives using the [collection boundaries](../../../docs/data-guide.md#collection-boundaries) and [taxonomy](../../../docs/taxonomy.md). Verify high-relevance candidates against primary sources. Deduplicate against all publication identities in the catalog according to the [identity rules](../../../docs/data-guide.md#work-identity-and-publication-history). Inspect the reported title and URL matches manually. Check the paper's publication date separately from repository creation.

Present each shortlisted work with title, stable identifier or official source, research question, possible contributions, inclusion rationale and uncertainties. Include the search window, partial results and unresolved duplicate candidates.

## Completion

Deliver the shortlist and source coverage summary, preserving candidate reports outside the worktree. Use [add-paper](../add-paper/SKILL.md) for accepted candidates and its guidance on announcing significant reviewed additions in `data/news.yaml`.
