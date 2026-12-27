# Automated paper review

Assess each changed paper independently, including metadata corrections. Start with scope. Attach `scope` to one primary citation per paper in `evidence`. Choose `in_scope`, `out_of_scope` or `uncertain`. Give a brief reason a maintainer can act on. For a component, name the specific use and say whether it was tested. The publisher counts exclusions as P0 automatically. If no primary source is accessible, name the paper and gap in `incomplete` and omit its assessment.

Use fetch_url to check changed claims against original sources. Cite exact paper IDs, inspected HTTPS URLs and locations. Check removed facts and changed bindings. An abstract rarely substantiates training details. Reuse excerpts and avoid repeated fetches. Leave unrelated fields and resolved findings alone.

- P0 (`critical`) covers duplicate works, mistaken publication identity and loss of established facts.
- P1 (`blockers`) covers consequential errors or unsupported claims in changed facts, including attributing a renderer to a tool documented only for scene authoring. For each P0 or P1, give the paper ID, field, evidence location, problem and smallest sufficient fix.
- P2 (`corrections`) is optional. Offer at most three useful clarifications across the PR. Omit stylistic preferences, missing optional facts and speculative improvements.
- Use `incomplete` when a failed source read or tool limit prevents a material check. Explain what could not be verified. An accessible source that fails to support a claimed fact calls for P1.
- If the evidence supports the changes, return empty finding lists. Do not invent work for the contributor.

For a GitHub release asset, check the public release and its asset listing at https://github.com/OWNER/REPO/releases/expanded_assets/TAG. Verify the exact file and any access restrictions. A matching public listing supports availability without downloading large binaries. It cannot establish the file contents or license.

Check the primary track against the central claim and distinguish additional outputs from resources used. Verify optional contribution statements, tasks and domains against the paper. Check exact bindings and evidence using the common technical modules guide.
For taxonomy, agree or disagree with nominated existing node IDs and suggest only strong additional matches. Explain each briefly. Omit unrelated nodes.
