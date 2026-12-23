"""Derive the Paper Index, identity mappings and research object indexes."""

import re

from cwm.catalog.facts import (
    EVALUATION_BINDING_FIELDS,
    EVALUATION_CONTEXT_FIELDS,
    comparison_reference_issues,
    delivery_modes,
    evaluation_object_refs,
    technical,
)
from cwm.catalog.fields import field_catalog
from cwm.catalog.identifiers import identifier_index, reference_keys, resolve_reference
from cwm.catalog.schema import load_schema, taxonomy_schema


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
        for evaluation in technical(paper).get("evaluations", []):
            for comparison in evaluation.get("comparisons", []):
                row = linked_row(paper, comparison, identities)
                row.update(
                    {
                        key: evaluation[key]
                        for key in (*EVALUATION_CONTEXT_FIELDS, *EVALUATION_BINDING_FIELDS)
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
                if row["kind"] != "comparison" or evaluation.get("role") != "used":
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
        "source_count": len(
            {row["source_id"] for row in entries if row["kind"] == "comparison" and row.get("role") == "used"}
        ),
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
            (technical(paper).get("benchmarks", []), "name", "defined_by"),
            (technical(paper).get("evaluations", []), "suite", "evaluated_by"),
        ):
            for entry in entries:
                if role == "evaluated_by" and entry.get("role") not in ("proposed", "used"):
                    continue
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
            for row in technical(paper).get(kind, []):
                key = (paper_id, row["id"])
                entries[key] = {
                    "paper": paper_id,
                    singular: row["id"],
                    "name": row["name"],
                    "detail_url": f"papers/{paper_id}.json",
                    "page_url": f"index.html?paper={paper_id}",
                }
    for paper in papers:
        for evaluation in technical(paper).get("evaluations", []):
            if evaluation.get("role") not in ("used", "proposed"):
                continue
            use = {"paper": paper["id"], "evidence": evaluation["evidence"]}
            use.update(
                {
                    key: evaluation[key]
                    for key in (*EVALUATION_CONTEXT_FIELDS, *EVALUATION_BINDING_FIELDS)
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


def machine_files(catalog, vocabularies):
    """Publish a lightweight Paper Index and complete records.

    The index deliberately contains no free-text abstracts. Use the bulk or
    per-paper records for exact text searches and linked-object predicates.
    """
    fields = (
        "id",
        "title",
        "short_title",
        "authors",
        "published",
        "date_basis",
        "tldr",
        "taxonomy",
    )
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
            dataset_count=len(technical(paper).get("datasets", [])),
            benchmark_count=len(technical(paper).get("benchmarks", [])),
            module_coverage=paper.get("module_coverage", {}),
        )
        datasets = technical(paper).get("datasets")
        if datasets and any(d.get("access") == "public" for d in datasets):
            entry["public_data"] = True
        elif datasets and all(d.get("access") in ("private", "restricted", "gated") for d in datasets):
            entry["public_data"] = False
        if delivery := delivery_modes(paper):
            entry["delivery"] = delivery
        for key in (
            "identifiers",
            "publications",
            "tasks",
            "domains",
            "track",
            "contributions",
            "author_statements",
            "github_stars",
            "github_star_basis",
            "hf_upvotes",
        ):
            if key in paper:
                entry[key] = paper[key]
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
        "agent_guide": "llms.txt",
        "research_scope": "scope.md",
        "taxonomy_schema": "taxonomy.schema.json",
        "benchmark_usage": benchmark_usage(catalog["papers"]),
    }
    if "community_metrics" in catalog:
        files["index.json"]["community_metrics"] = catalog["community_metrics"]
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
    files["fields.json"] = field_catalog()
    files["vocabularies.json"] = vocabularies
    files["index.json"]["fields"] = "fields.json"
    files["curation.json"] = catalog["curation"]
    files["schema.json"] = load_schema()
    files["taxonomy.schema.json"] = taxonomy_schema()
    return files
