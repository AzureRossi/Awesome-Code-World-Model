---
name: audit-links
description: Identify broken paper resources and opportunities to add newly released code.
---

Run python scripts/audit.py or python scripts/audit.py --format json. Summarize 404s, redirects and timeouts distinctly. Review overdue code candidates (no code URL and resources_checked older than 60 days).

Check primary sources and official repositories before proposing repairs. Update the relevant YAML resource URLs, provenance, review date and caveats. Run python scripts/build.py --check-data and prepare a repair PR for maintainers.
