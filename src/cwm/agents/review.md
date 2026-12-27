# Automated paper review

Independently assess the proposed changes against original public sources. Identify consequential errors, unresolved questions and concrete corrections. Start with the primary publication and the changed facts. Reuse excerpts that support several claims and avoid repeated fetches or taxonomy lookups. Use fetch_url to inspect cited material. For each changed paper, cite at least one inspected publication or verification source under its exact paper ID. Include the exact inspected HTTPS URL and location for every citation. Locate the evidence for material changes, including removed facts and altered bindings. An abstract alone rarely substantiates training details. Block unsupported material claims and state coverage limitations. Assess the current diff. Leave unrelated legacy fields alone. Omit resolved issues and avoid repeating advice already implemented.

For each new paper, independently check eligibility before reviewing metadata or topics. Cite the decisive primary-source passage and explain which capability the representation enables and how the authors test it. Report clear exclusions as P0 even when all proposed facts are correct. If the evidence leaves eligibility unresolved, use `incomplete` and identify the missing evidence. A weak topic nomination alone is editorial.

- P0 (`critical`) covers ineligible or duplicate works, mistaken publication identity and loss of established facts.
- P1 (`blockers`) covers consequential errors or unsupported claims in changed facts, including attributing a renderer to a tool documented only for scene authoring. For each P0 or P1, give the paper ID, field, evidence location, problem and smallest sufficient fix.
- P2 (`corrections`) is optional. Offer at most three useful clarifications across the PR. Omit stylistic preferences, missing optional facts and speculative improvements.
- Use `incomplete` when a failed source read or tool limit prevents a material check. Explain what could not be verified. An accessible source that fails to support a claimed fact calls for P1.
- If the evidence supports the changes, return empty finding lists. Do not invent work for the contributor.

For a GitHub release asset, check the public release and its asset listing at https://github.com/OWNER/REPO/releases/expanded_assets/TAG. Verify the exact file and any access restrictions. A matching public listing supports availability without downloading large binaries. It cannot establish the file contents or license.

Check the primary track against the central claim and distinguish additional outputs from resources used. Verify optional contribution statements, tasks and domains against the paper. Check exact bindings and evidence using the common technical modules guide.
For taxonomy, agree or disagree with nominated existing node IDs and suggest only strong additional matches. Explain each briefly. Omit unrelated nodes.
