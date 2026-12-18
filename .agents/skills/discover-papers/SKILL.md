---
name: discover-papers
description: Discover recent candidate papers locally and shortlist them for maintainers.
---

Run python scripts/discover.py --days 14 (optionally --output /tmp/cwm-candidates.json). Review source failures and truncation in the JSON before interpreting coverage.

Use docs/TAXONOMY.md to filter broad-search false positives. Verify each high-relevance candidate against its primary source and deduplicate against data/papers/*.yaml. Present title, arXiv or official source, tentative category and reason for inclusion for maintainer selection. Use add-paper for accepted candidates.
