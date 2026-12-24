"""Cross-reference and vocabulary checks for the optional, evidence-scoped facts."""

from pydantic import MISSING, ValidationError

from cwm.catalog import CatalogIssue, paper_file
from cwm.catalog.fields import source_fields
from cwm.catalog.identifiers import (
    identifier_fields,
    identifier_index,
    identifier_key,
    reference_keys,
    resolve_reference,
)
from cwm.schema.terms.schema import Vocabularies
from cwm.schema.terms.verification import MISSING_STATES

# These fields distinguish evaluations even when the evidence location is shared.
EVALUATION_CONTEXT_FIELDS = ("suite", "version", "task", "split", "role")
EVALUATION_BINDING_FIELDS = ("protocol", "datasets", "dataset_refs", "models")


def technical(paper):
    value = paper.get("technical_details")
    return value if isinstance(value, dict) else {}


def evidence_rows(value):
    return value if isinstance(value, list) else [value]


def evaluation_object_refs(paper_id, evaluation):
    """Yield (kind, owner, object ID, source field) for exact evaluation bindings."""
    if "protocol" in evaluation:
        protocol = evaluation["protocol"]
        yield "benchmark", protocol["paper"], protocol["benchmark"], "protocol"
    for dataset_id in evaluation.get("datasets", []):
        yield "dataset", paper_id, dataset_id, "datasets"
    for dataset in evaluation.get("dataset_refs", []):
        yield "dataset", dataset["paper"], dataset["dataset"], "dataset_refs"


def evaluation_targets(papers):
    for paper in papers:
        details = technical(paper)
        for kind in ("benchmark", "dataset"):
            for row in details.get(kind + "s", []):
                yield (kind, paper["id"], row["id"]), row


def affected_evaluations(papers, before, after):
    """Identify other works whose evaluations use a revised dataset or protocol."""
    owner = before.get("id")
    current = dict(evaluation_targets([after]))
    changed = {key for key, row in evaluation_targets([before]) if current.get(key) != row}
    if not changed:
        return []
    return sorted(
        {
            paper["id"]
            for paper in papers
            if paper["id"] != owner
            for evaluation in technical(paper).get("evaluations", [])
            for kind, target, identifier, _ in evaluation_object_refs(paper["id"], evaluation)
            if (kind, target, identifier) in changed
        }
    )


def evaluation_reference_issues(papers):
    def issue(identifier, field, code, message):
        return CatalogIssue(
            paper_file(identifier), field, code, message, "Use an exact documented work and object ID."
        )

    targets = {key for key, _ in evaluation_targets(papers)}
    for paper in papers:
        for i, evaluation in enumerate(technical(paper).get("evaluations", [])):
            seen = set()
            for kind, owner, identifier, field in evaluation_object_refs(paper["id"], evaluation):
                target = (kind, owner, identifier)
                path = f"technical_details.evaluations.{i}.{field}"
                if target not in targets:
                    yield issue(paper["id"], path, "reference", f"Unknown {kind} {identifier} on {owner}")
                if target in seen:
                    yield issue(
                        paper["id"],
                        path,
                        "duplicate",
                        "Do not repeat a local evaluation dataset as a cross-work reference",
                    )
                seen.add(target)


MISSING_TERMS = set(MISSING_STATES) - {"unrecorded", "false", "null"}


def delivery_modes(paper):
    """Collect reported delivery modes without inferring model properties."""
    details = technical(paper)
    return list(
        dict.fromkeys(
            [
                *(
                    mode
                    for config in details.get("video_generation", {}).get("configurations", [])
                    for mode in config.get("delivery", [])
                ),
                *(mode for model in details.get("models", []) for mode in model.get("delivery", [])),
            ]
        )
    )


def resolve_term(vocabulary, term):
    """Resolve an alias to a canonical vocabulary ID, or return None."""
    values = vocabulary.get("values", {})
    mappings = vocabulary.get("aliases", {})
    seen = set()
    while term in mappings:
        if term in seen:
            return None
        seen.add(term)
        term = mappings[term]
    return term if term in values else None


def comparison_reference_issues(papers, by_external=None):
    """Check exact reference targets and duplicate method rows in each group."""

    def issue(identifier, field, code, message):
        return CatalogIssue(
            paper_file(identifier),
            field,
            code,
            message,
            "Check the method citation in the same evaluation context.",
        )

    if by_external is None:
        by_external = identifier_index(papers)["by_external"]

    def inspect(paper, row, path):
        reference = row.get("reference", {})
        for kind, value, field in identifier_fields(reference, f"{path}.reference."):
            if not identifier_key(value, kind):
                yield issue(paper["id"], field, "identifier", f"Invalid {kind} reference: {value}")
        try:
            target = resolve_reference(reference, by_external)
        except ValueError as exc:
            yield issue(paper["id"], f"{path}.reference", "reference", str(exc))
            return
        if target == paper["id"] and row.get("kind") != "ablation":
            yield issue(
                paper["id"],
                f"{path}.reference",
                "reference",
                "An external reference cannot reference the source paper itself",
            )
        return {f"id:{target}"} if target else set(reference_keys(reference))

    for paper in papers:
        for i, evaluation in enumerate(technical(paper).get("evaluations", [])):
            seen = {}
            for j, comparison in enumerate(evaluation.get("comparisons", [])):
                path = f"technical_details.evaluations.{i}.comparisons.{j}"
                keys = yield from inspect(paper, comparison, path)
                if keys is None:
                    continue
                label = comparison["label"].casefold().strip()
                group = (comparison.get("kind", "comparison"), label)
                previous = seen.setdefault(group, [])
                if any(keys & other or not keys and not other for other in previous):
                    yield issue(
                        paper["id"],
                        path,
                        "duplicate",
                        "Repeated method variant in the same comparison context",
                    )
                previous.append(keys)
        for i, relation in enumerate(paper.get("relations", [])):
            yield from inspect(paper, relation, f"relations.{i}")


def vocabulary_issues(vocabularies):
    """Yield validation issues independent of individual paper records."""

    def issue(field, message):
        return CatalogIssue(
            "src/cwm/schema/terms/",
            field,
            "vocabulary",
            message,
            "Check the vocabulary and task group definitions.",
        )

    try:
        source = Vocabularies.model_validate(vocabularies)
    except ValidationError as exc:
        for error in exc.errors(include_url=False, include_input=False):
            yield issue(".".join(map(str, error["loc"])), error["msg"])
        return
    used = {}
    for field in source_fields().values():
        if name := field.get("vocabulary"):
            used.setdefault(name, set()).update(field.get("options", ()))
    for name in sorted(set(used) | set(source.vocabularies)):
        vocabulary = source.vocabularies.get(name)
        if not vocabulary or used.get(name) != set(vocabulary.values):
            yield issue(f"vocabularies.{name}", "Schema options and documented term IDs differ")
    for name, vocabulary in source.vocabularies.items():
        field = f"vocabularies.{name}"
        values = vocabulary.values
        aliases = {} if vocabulary.aliases is MISSING else vocabulary.aliases
        parents = {} if vocabulary.parents is MISSING else vocabulary.parents
        for key in ("definitions", "examples", "includes", "excludes"):
            descriptions = getattr(vocabulary, key)
            if descriptions is not MISSING and not set(descriptions) <= values.keys():
                yield issue(field, f"Unknown term in {key}")
        if set(values) & set(aliases):
            yield issue(field, "Canonical and alias IDs must be disjoint")
        for term in aliases:
            if resolve_term(vocabularies["vocabularies"][name], term) is None:
                yield issue(field, f"Unresolved or cyclic alias: {term}")
        for child, parent in parents.items():
            if not {child, parent} <= values.keys() or {child, parent} & MISSING_TERMS:
                yield issue(field, f"Invalid hierarchy edge: {child} → {parent}")
            seen = {child}
            node = parent
            while node in parents:
                if node in seen:
                    yield issue(field, f"Cyclic hierarchy at {node}")
                    break
                seen.add(node)
                node = parents[node]
    task_vocab = source.vocabularies.get("task")
    tasks = set(task_vocab.values) if task_vocab else set()
    group_ids = [group.id for group in source.task_groups]
    group_tasks = [task for group in source.task_groups for task in group.tasks]
    if (
        len(set(group_ids)) != len(group_ids)
        or len(set(group_tasks)) != len(group_tasks)
        or set(group_tasks) != tasks
    ):
        yield issue("task_groups", "Each task must occur in one unique task group")
