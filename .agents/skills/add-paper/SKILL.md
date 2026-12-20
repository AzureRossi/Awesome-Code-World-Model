---
name: add-paper
description: Prepare and verify a unique paper record from primary sources.
---

1. Check `data/papers/*.yaml` for the canonical arXiv ID or DOI and resource URLs. Normalized titles suggest possible duplicates for review. Consult `docs/TAXONOMY.md` for the collection boundary.
2. Retrieve original bibliography and abstract. Verify the TL;DR, primary category and contribution against the primary source. Preserve the submitter's original context in the draft review notes.
3. Write `data/papers/<id>.yaml` following `schema/paper.schema.json` and `data/taxonomy.json`. Use `verification.status: draft` throughout automated intake. Only a human reviewer may set it to `verified` after checking the core facts. When updating a verified record, stage proposed additions in a draft review and retain the existing published facts until they are reviewed.
4. Select optional modules using `scripts/prompts/classify.md` and the source schema. For datasets, releases, models, conditions, training stages and evaluation groups, record local IDs and reference the actual object. Keep original resource links, exact evidence locations and scope. Missing fields denote information not yet collected. Use explicit unknown or negative values only as defined by the taxonomy and justified by source evidence.
5. For technical extraction, inspect the relevant article section, table, official repository or provider card. If access is unavailable, keep known facts and a human review checklist. Only the paper source YAML belongs in the collection, while audit reports and temporary notes stay outside tracked data.
6. Verify schema and cross-references, including linked resources and dataset uses. `python scripts/build.py --check-data --format json` enforces the publication gate and rejects draft records. Resolve every reported issue and obtain human approval before merging. Generated repository documents and site files come from the build script.
