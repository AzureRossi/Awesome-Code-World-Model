"""Derive machine-readable discovery, identity and research object indexes."""

import re

from cwm.catalog.facts import (
    EVALUATION_BINDING_FIELDS,
    EVALUATION_CONTEXT_FIELDS,
    comparison_reference_issues,
    delivery_modes,
    evaluation_object_refs,
)
from cwm.catalog.identifiers import identifier_index, reference_keys, resolve_reference
from cwm.catalog.schema import load_schema


def object_anchor(kind, paper_id, object_id):
    """Paper and local IDs are permanent; double hyphen separates the keys."""
    return f"{kind}-{paper_id}--{object_id}"


def linked_row(paper, fact, identities):
    """Expose source and resolved target without changing the source reference."""
    row = {key: fact[key] for key in ("label", "reference", "evidence", "result_source") if key in fact}
    row["source_id"] = paper["id"]
    target = resolve_reference(fact.get("reference", {}), identities["by_external"])
    if target == paper["id"] and fact.get("kind") != "ablation":
        raise ValueError(f"External reference points to its source: {target}")
    if target and target != paper["id"]:
        row["target_id"] = target
    return row


def comparison_index(papers, coverage, identities=None):
    """Index reported experimental comparisons by target, aliases and suite."""
    identities = identities if identities is not None else identifier_index(papers)
    issues = list(comparison_reference_issues(papers, identities["by_external"]))
    if issues:
        raise ValueError(f"{issues[0][0]}: {issues[0][1]}: {issues[0][3]}")
    entries, by_reference, by_target, by_suite = [], {}, {}, {}
    for paper in sorted(papers, key=lambda p: p["id"]):
        for evaluation in paper.get("evaluations", []):
            for comparison in evaluation.get("comparisons", []):
                row = linked_row(paper, comparison, identities)
                row.update(
                    {
                        key: evaluation[key]
                        for key in (*EVALUATION_CONTEXT_FIELDS, *EVALUATION_BINDING_FIELDS, "other_terms")
                        if key in evaluation
                    }
                )
                row.update(
                    kind=comparison.get("kind", "comparison"),
                    evidence=comparison.get("evidence", evaluation["evidence"]),
                    evaluation_evidence=evaluation["evidence"],
                )
                position = len(entries)
                entries.append(row)
                if row["kind"] != "comparison":
                    continue
                keys = set(reference_keys(comparison.get("reference", {})))
                if target := row.get("target_id"):
                    by_target.setdefault(target, []).append(position)
                    keys.update(identities["by_id"][target])
                    keys.add(f"id:{target}")
                for key in sorted(keys):
                    by_reference.setdefault(key, []).append(position)
                if "suite" in row:
                    by_suite.setdefault(row["suite"], []).append(position)
    if not entries:
        return None
    return {
        "paper_count": len(papers),
        "source_count": len({row["source_id"] for row in entries if row["kind"] == "comparison"}),
        "module_coverage": coverage.get("evaluations", {}),
        "entries": entries,
        "by_reference": dict(sorted(by_reference.items())),
        "by_target": dict(sorted(by_target.items())),
        "by_suite": dict(sorted(by_suite.items())),
    }


def benchmark_usage(papers):
    """Text lookup by exact reported name, without inferring object identity."""
    usage = {}
    for paper in papers:
        for entries, field, role in (
            (paper.get("benchmarks", []), "name", "defined_by"),
            (paper.get("evaluations", []), "suite", "evaluated_by"),
        ):
            for entry in entries:
                if name := entry.get(field):
                    group = usage.setdefault(name, {"defined_by": set(), "evaluated_by": set()})
                    relation = (
                        "proposed_by" if role == "evaluated_by" and entry.get("role") == "proposed" else role
                    )
                    group.setdefault(relation, set()).add(paper["id"])
    return {
        name: {role: sorted(ids) for role, ids in groups.items()} for name, groups in sorted(usage.items())
    }


def research_objects(papers):
    """Expose stable compound keys and evidence-backed uses of specific objects."""
    objects = {kind: {} for kind in ("benchmarks", "datasets")}
    for paper in papers:
        paper_id = paper["id"]
        for kind, entries in objects.items():
            singular = kind[:-1]
            for row in paper.get(kind, []):
                key = (paper_id, row["id"])
                entries[key] = {
                    "paper": paper_id,
                    singular: row["id"],
                    "name": row["name"],
                    "detail_url": f"papers/{paper_id}.json",
                    "static_url": ("benchmarks.html#" if singular == "benchmark" else "readme.html#")
                    + object_anchor(singular, *key),
                }
    for paper in papers:
        for evaluation in paper.get("evaluations", []):
            use = {"paper": paper["id"], "evidence": evaluation["evidence"]}
            use.update(
                {
                    key: evaluation[key]
                    for key in (*EVALUATION_CONTEXT_FIELDS, *EVALUATION_BINDING_FIELDS, "other_terms")
                    if key in evaluation
                }
            )
            bindings = dict.fromkeys(
                reference[:3] for reference in evaluation_object_refs(paper["id"], evaluation)
            )
            for kind, owner, identifier in bindings:
                target = objects[kind + "s"][(owner, identifier)]
                relation = "proposed_by" if evaluation.get("role") == "proposed" else "evaluated_by"
                uses = target.setdefault(relation, [])
                if use not in uses:
                    uses.append(use)
    return {kind: list(entries.values()) for kind, entries in objects.items()}


def machine_files(catalog, vocabularies, *, schema=None):
    """Publish a lightweight discovery index and complete records.

    The index deliberately contains no free-text abstracts. Use the bulk or
    per-paper records for exact text searches and linked-object predicates.
    """
    fields = ("id", "title", "short_title", "authors", "published", "date_basis", "scope", "dimensions")
    index, files = [], {}
    identities = identifier_index(catalog["papers"])
    for paper in catalog["papers"]:
        identifier = paper["id"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", identifier):
            raise ValueError(f"Invalid public identifier: {identifier}")
        links = {
            "detail_url": f"papers/{identifier}.json",
            "page_url": f"index.html?paper={identifier}",
            "source": paper["verification"]["source"],
        }
        entry = {k: paper[k] for k in fields if k in paper}
        entry.update(
            links,
            resource_kinds=sorted({r["kind"] for r in paper.get("resources", [])}),
            resource_status=paper["resource_status"]["status"],
            public_data=any(d.get("access") == "public" for d in paper.get("datasets", [])),
            dataset_count=len(paper.get("datasets", [])),
            benchmark_count=len(paper.get("benchmarks", [])),
            delivery=delivery_modes(paper),
            module_coverage=paper.get("module_coverage", {}),
        )
        for key in (
            "identifiers",
            "publications",
            "tasks",
            "author_statements",
            "github_stars",
            "github_star_basis",
            "hf_upvotes",
        ):
            if key in paper:
                entry[key] = paper[key]
        if "contributions" in paper:
            entry["contributions"] = [
                {k: c[k] for k in ("kind", "primary") if k in c} for c in paper["contributions"]
            ]
        index.append(entry)
        files[links["detail_url"]] = {**links, "paper": paper}
    coverage = catalog.get("module_coverage", {})
    objects = research_objects(catalog["papers"])
    files["index.json"] = {
        "publication": catalog.get("publication", "preview"),
        "curated_at": catalog["curated_at"],
        "paper_count": len(index),
        "benchmark_count": len(objects["benchmarks"]),
        "dataset_count": len(objects["datasets"]),
        "module_coverage": coverage,
        "papers": index,
        "identifiers": identities,
        "objects": objects,
        "curation_index": "curation.json",
        "vocabularies": "vocabularies.json",
        "schema": "schema.json",
        "benchmark_usage": benchmark_usage(catalog["papers"]),
    }
    if "community_signals" in catalog:
        files["index.json"]["community_signals"] = catalog["community_signals"]
    relations = [
        {**linked_row(paper, relation, identities), "kind": relation["kind"]}
        for paper in sorted(catalog["papers"], key=lambda p: p["id"])
        for relation in paper.get("relations", [])
    ]
    if relations:
        files["index.json"]["relations"] = relations
    comparisons = comparison_index(catalog["papers"], coverage, identities)
    if comparisons:
        files["comparisons.json"] = {**comparisons, "curated_at": catalog["curated_at"]}
        files["index.json"]["comparison_index"] = "comparisons.json"
    files["vocabularies.json"] = vocabularies
    files["curation.json"] = catalog["curation"]
    files["schema.json"] = schema if schema is not None else load_schema()
    return files
