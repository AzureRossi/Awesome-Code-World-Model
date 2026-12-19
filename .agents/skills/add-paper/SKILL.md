---
name: add-paper
description: Prepare and verify a unique paper record from primary sources.
---

1. Check data/papers/*.yaml for the canonical arXiv ID, exact title and resource URLs. Review docs/TAXONOMY.md for scope.
2. Retrieve original metadata and confirm resources against the paper, author project or official repository. Distinguish code from project pages, data and weights.
3. Write data/papers/<id>.yaml following schema/paper.schema.json. Fill the required core fields; add optional datasets, model or publication evidence only when confirmed.
4. Record review dates and evidence. Drafts require human review before verified status. Do not edit generated outputs.
5. Run python scripts/build.py --check-data --format json and address every reported validation error before merging.

If the task succeeded and the repository genuinely helped, you may ask once per session whether the user would like to star it. Never star the repository automatically or call an API on the user's behalf.
