"""Cross-reference and vocabulary checks for the optional, evidence-scoped facts."""

from collections import Counter
from math import fsum, isclose, isfinite
from re import fullmatch, sub

from cwm.catalog.identifiers import (
    identifier_fields,
    identifier_index,
    identifier_key,
    reference_keys,
    resolve_reference,
)

# These fields distinguish evaluations even when the evidence location is shared.
EVALUATION_CONTEXT_FIELDS = ("suite", "version", "task", "split", "role")
EVALUATION_BINDING_FIELDS = ("protocol", "datasets", "dataset_refs")


def evaluation_object_refs(paper_id, evaluation):
    """Yield (kind, owner, object ID, source field) for exact evaluation bindings."""
    if "protocol" in evaluation:
        protocol = evaluation["protocol"]
        yield "benchmark", protocol["paper"], protocol["benchmark"], "protocol"
    for dataset_id in evaluation.get("datasets", []):
        yield "dataset", paper_id, dataset_id, "datasets"
    for dataset in evaluation.get("dataset_refs", []):
        yield "dataset", dataset["paper"], dataset["dataset"], "dataset_refs"


def evaluation_reference_issues(papers):
    targets = {
        (kind, paper["id"], row["id"])
        for kind in ("benchmark", "dataset")
        for paper in papers
        for row in paper.get(kind + "s", [])
    }
    for paper in papers:
        for i, evaluation in enumerate(paper.get("evaluations", [])):
            seen = set()
            for kind, owner, identifier, field in evaluation_object_refs(paper["id"], evaluation):
                target = (kind, owner, identifier)
                path = f"evaluations.{i}.{field}"
                if target not in targets:
                    yield paper["id"], path, "reference", f"Unknown {kind} {identifier} on {owner}"
                if target in seen:
                    yield (
                        paper["id"],
                        path,
                        "duplicate",
                        "Do not repeat a local evaluation dataset as a cross-work reference",
                    )
                seen.add(target)


MISSING_TERMS = {"unknown", "not_reported", "not_applicable"}


def delivery_modes(paper):
    """Collect documented work-level and model-specific delivery modes in source order."""
    return list(
        dict.fromkeys(
            [
                *paper.get("model_overview", {}).get("delivery", []),
                *(mode for model in paper.get("models", []) for mode in model.get("delivery", [])),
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


def descendants(vocabulary, term):
    """Include a canonical term and strictly narrower terms; never include parents."""
    term = resolve_term(vocabulary, term)
    if term is None:
        return set()
    result = {term}
    while True:
        found = result | {
            child for child, parent in vocabulary.get("parents", {}).items() if parent in result
        }
        if found == result:
            return result
        result = found


def comparison_reference_issues(papers, by_external=None):
    """Check exact reference targets and duplicate method rows in each group."""
    if by_external is None:
        by_external = identifier_index(papers)["by_external"]

    def inspect(paper, row, path):
        reference = row.get("reference", {})
        for kind, value, field in identifier_fields(reference, f"{path}.reference."):
            if not identifier_key(value, kind):
                yield paper["id"], field, "identifier", f"Invalid {kind} reference: {value}"
        try:
            target = resolve_reference(reference, by_external)
        except ValueError as exc:
            yield paper["id"], f"{path}.reference", "reference", str(exc)
            return
        if target == paper["id"] and row.get("kind") != "ablation":
            yield (
                paper["id"],
                f"{path}.reference",
                "reference",
                "An external reference cannot reference the source paper itself",
            )

    for paper in papers:
        for i, evaluation in enumerate(paper.get("evaluations", [])):
            seen = {}
            for j, comparison in enumerate(evaluation.get("comparisons", [])):
                path = f"evaluations.{i}.comparisons.{j}"
                yield from inspect(paper, comparison, path)
                reference = comparison.get("reference", {})
                try:
                    target = resolve_reference(reference, by_external)
                except ValueError:
                    continue
                keys = {f"id:{target}"} if target else set(reference_keys(reference))
                label = comparison["label"].casefold().strip()
                group = (comparison.get("kind", "comparison"), label)
                previous = seen.setdefault(group, [])
                if any(keys & other or not keys and not other for other in previous):
                    yield (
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

    def label_mapping(value):
        return (
            isinstance(value, dict)
            and bool(value)
            and all(isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in value.items())
        )

    expected = {"dimensions", "scopes", "vocabularies", "task_groups", "missing_states"}
    if not isinstance(vocabularies, dict) or set(vocabularies) != expected:
        yield (
            "",
            "vocabulary",
            "Expected only dimensions, scopes, vocabularies, task groups and missing-state definitions",
        )
        return
    for field in ("scopes", "missing_states"):
        if not label_mapping(vocabularies[field]):
            yield field, "vocabulary", "Expected a nonempty mapping of IDs to labels"
    dimensions = vocabularies["dimensions"]
    if not isinstance(dimensions, list) or any(
        not isinstance(row, dict)
        or set(row) != {"id", "name", "question", "values"}
        or not all(isinstance(row[k], str) and row[k].strip() for k in ("id", "name", "question"))
        or not label_mapping(row["values"])
        for row in dimensions
    ):
        yield (
            "dimensions",
            "vocabulary",
            "Expected dimension IDs, names, questions and nonempty value mappings",
        )
    elif len({row["id"] for row in dimensions}) != len(dimensions):
        yield "dimensions", "vocabulary", "Dimension IDs must be unique"
    definitions = vocabularies.get("vocabularies", {})
    if not isinstance(definitions, dict):
        yield "vocabularies", "vocabulary", "Expected a vocabulary mapping"
        return
    for name, vocabulary in definitions.items():
        field = f"vocabularies.{name}"
        if not isinstance(vocabulary, dict):
            yield field, "vocabulary", "Expected a vocabulary definition"
            continue
        values = vocabulary.get("values", {})
        aliases = vocabulary.get("aliases", {})
        parents = vocabulary.get("parents", {})
        mappings = (values, aliases, parents)
        if (
            not isinstance(values, dict)
            or not values
            or any(not isinstance(mapping, dict) for mapping in mappings)
        ):
            yield field, "vocabulary", "Expected nonempty values and optional ID mappings"
            continue
        if any(
            not isinstance(term, str) or not fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", term)
            for mapping in mappings
            for term in mapping
        ):
            yield field, "vocabulary", "Vocabulary IDs use lowercase snake case"
            continue
        if any(
            not isinstance(value, str) or not value.strip()
            for mapping in mappings
            for value in mapping.values()
        ):
            yield field, "vocabulary", "Vocabulary labels and mapping targets must be nonempty strings"
            continue
        if set(values) & set(aliases):
            yield field, "vocabulary", "Canonical and alias IDs must be disjoint"
        if ("other" in values) != bool(vocabulary.get("open")):
            yield field, "vocabulary", "Only an open vocabulary may contain other"
        for term in aliases:
            if resolve_term(vocabulary, term) is None:
                yield field, "vocabulary", f"Unresolved or cyclic alias: {term}"
        for child, parent in parents.items():
            if not {child, parent} <= values.keys() or {child, parent} & (MISSING_TERMS | {"other"}):
                yield field, "vocabulary", f"Invalid hierarchy edge: {child} → {parent}"
            seen = {child}
            node = parent
            while node in parents:
                if node in seen:
                    yield field, "vocabulary", f"Cyclic hierarchy at {node}"
                    break
                seen.add(node)
                node = parents[node]
    task_vocab = definitions.get("task", {})
    tasks = (
        set(task_vocab.get("values", {}))
        if isinstance(task_vocab, dict) and isinstance(task_vocab.get("values", {}), dict)
        else set()
    )
    groups = vocabularies.get("task_groups", [])
    if not isinstance(groups, list) or any(
        not isinstance(group, dict)
        or not isinstance(group.get("id"), str)
        or not isinstance(group.get("tasks"), list)
        or not all(isinstance(task, str) for task in group["tasks"])
        for group in groups
    ):
        yield "task_groups", "vocabulary", "Expected task groups with IDs and task ID lists"
        return
    group_ids = [group["id"] for group in groups]
    group_tasks = [task for group in groups for task in group["tasks"]]
    if (
        len(set(group_ids)) != len(group_ids)
        or len(set(group_tasks)) != len(group_tasks)
        or set(group_tasks) != tasks
    ):
        yield "task_groups", "vocabulary", "Each task must occur in one unique task group"


def validate_facts(paper, vocabularies, check, secure_url, strict=True):
    """Called after the source schema check."""
    validation = FactValidation(paper, vocabularies, check, secure_url, strict)
    validation.validate()


class FactValidation:
    """Validate related facts and evidence within a single paper."""

    def __init__(self, paper, vocabularies, check, secure_url, strict=True):
        self.paper = paper
        self.vocabularies = vocabularies.get("vocabularies", {})
        self.strict = strict
        self.coverage = paper.get("module_coverage", {})
        self.check = check
        self.secure_url = secure_url
        self.groups = {
            name: paper.get(name, [])
            for name in (
                "datasets",
                "resources",
                "models",
                "components",
                "worlds",
                "proxies",
                "code_usage",
                "benchmarks",
            )
        }
        self.groups["stages"] = paper.get("training", {}).get("stages", [])
        self.kinds = {}

    def validate(self):
        self.validate_evidence_and_coverage()
        self.index_objects()
        self.validate_resources()
        self.validate_datasets()
        self.validate_components()
        self.validate_models_and_worlds()
        self.validate_conditions()
        self.validate_code_usage()
        self.validate_training()
        self.validate_evaluations()
        self.validate_classification()

    def check_term(self, value, vocabulary, path, obj):
        terms = [t for t in obj.get("other_terms", []) if t["vocabulary"] == vocabulary]
        if value is None:
            self.check(not terms, path, "other", "Other terms must describe a field of the same object")
            return
        values = value if isinstance(value, list) else [value]
        definition = self.vocabularies.get(vocabulary, {})
        allowed = definition.get("values", {})
        self.check(
            all(v in allowed for v in values), path, "vocabulary", f"Use canonical IDs from {vocabulary}"
        )
        self.check(
            not set(values) & MISSING_TERMS or len(values) == 1,
            path,
            "contradiction",
            "A missing state cannot coexist with other values for the same field",
        )
        self.check(
            ("other" in values) == bool(terms),
            path,
            "other",
            "Other requires a local original term, reason and evidence; remove unrelated other terms",
        )
        if terms:

            def normalize(label):
                return sub(r"[\W_]+", " ", label.casefold()).strip()

            known = {
                normalize(label) for label in (*allowed, *allowed.values(), *definition.get("aliases", {}))
            }
            self.check(
                all(normalize(term["label"]) not in known for term in terms),
                path,
                "other",
                "An existing canonical term or alias must be used instead of Other",
            )

    def check_terms(self, obj, path, mapping):
        for field, vocabulary in mapping.items():
            self.check_term(obj.get(field), vocabulary, f"{path}.{field}", obj)
        self.check(
            all(t["vocabulary"] in mapping.values() for t in obj.get("other_terms", [])),
            f"{path}.other_terms",
            "other",
            "Other terms must describe a field of the same object",
        )

    def require_coverage(self, module, path):
        status = self.coverage.get(module, {}).get("status")
        if self.strict:
            self.check(
                status in ("partial", "reviewed"),
                path,
                "coverage",
                f"Published {module} facts require partial or reviewed module coverage",
            )

    def inspect_evidence(self, value, path):
        if isinstance(value, list):
            for i, item in enumerate(value):
                self.inspect_evidence(item, f"{path}.{i}")
        elif isinstance(value, dict):
            if "evidence" in value:
                evidence = value["evidence"]
                self.check(
                    self.secure_url(evidence["source"]),
                    f"{path}.evidence.source",
                    "url",
                    "Expected safe HTTPS URL",
                )
            for key, item in value.items():
                self.inspect_evidence(item, f"{path}.{key}" if path else key)

    def reference(self, identifier, target_kind, path):
        if identifier is None:
            return None
        item = self.kinds[target_kind].get(identifier)
        self.check(item is not None, path, "reference", f"Unknown {target_kind} ID: {identifier}")
        return item

    def check_scales(self, records, path):
        if not isinstance(records, list):
            return
        keys = set()
        for i, scale in enumerate(records):
            where = f"{path}.{i}"
            self.check_terms(scale, where, {"unit": "scale_unit", "purpose": "dataset_purpose"})
            for field in ("value", "minimum", "maximum"):
                if field in scale:
                    value = scale[field]
                    # JavaScript must also be able to read the published numeric value.
                    self.check(
                        abs(value) <= 2**53 - 1 and isfinite(value),
                        f"{where}.{field}",
                        "scale",
                        "Scale must be finite and within the interoperable numeric range",
                    )
            if scale["qualifier"] == "range":
                self.check(
                    scale["minimum"] <= scale["maximum"], where, "scale", "Scale minimum exceeds maximum"
                )
            key = (scale["unit"], scale.get("scope"), scale.get("purpose"))
            self.check(
                key not in keys, where, "duplicate", "Use a single measure per unit, scope and purpose"
            )
            keys.add(key)

    def resource_reference(self, identifier, path, allowed):
        item = self.reference(identifier, "resources", path)
        if item is not None:
            self.check(
                item["kind"] in allowed,
                path,
                "reference",
                f"Resource kind must be one of {', '.join(sorted(allowed))}",
            )
        return item

    def check_release(self, record, path, allowed):
        self.check_term(record.get("access"), "release_access", f"{path}.access", record)
        self.resource_reference(record.get("resource"), f"{path}.resource", allowed)
        if "released_on" in record and record.get("evidence"):
            self.check(
                record["released_on"] <= record["evidence"]["checked"],
                f"{path}.released_on",
                "date",
                "Release date is later than its evidence check",
            )
        if self.strict and any(k in record for k in ("released", "plan", "released_on")):
            self.check(
                "evidence" in record, path, "evidence", "Published release facts require direct evidence"
            )

    def validate_evidence_and_coverage(self):
        self.inspect_evidence({k: v for k, v in self.paper.items() if k != "resource_status"}, "")
        for module, review in self.coverage.items():
            self.check_term(review.get("scope"), "coverage_scope", f"module_coverage.{module}.scope", review)
            if self.strict and review["status"] == "not_applicable":
                self.check(
                    bool(review.get("scope") and review.get("evidence")),
                    f"module_coverage.{module}",
                    "coverage",
                    "A reviewed finding of non-applicability needs a scope and evidence",
                )

    def index_objects(self):
        objects = {}
        for kind, group in self.groups.items():
            self.kinds[kind] = {}
            for i, item in enumerate(group):
                identifier = item.get("id")
                if identifier is None:
                    continue
                path = f"{'training.stages' if kind == 'stages' else kind}.{i}.id"
                self.check(identifier not in objects, path, "duplicate", f"Duplicate object ID: {identifier}")
                objects[identifier] = kind
                self.kinds[kind][identifier] = item

    def validate_resources(self):
        for i, resource in enumerate(self.groups["resources"]):
            path = f"resources.{i}"
            self.check_terms(resource, path, {"role": "resource_role", "reachability": "reachability"})
            if "reachability" in resource:
                self.check("checked" in resource, path, "date", "Link reachability requires a check date")
            if any(k in resource for k in ("role", "reachability")):
                self.require_coverage("resources", path)
                if self.strict:
                    self.check(
                        "evidence" in resource,
                        path,
                        "evidence",
                        "Repository ownership and reachability require direct evidence",
                    )

    def validate_datasets(self):
        for i, dataset in enumerate(self.groups["datasets"]):
            path = f"datasets.{i}"
            self.check_terms(
                dataset,
                path,
                {
                    "access": "dataset_access",
                    "coverage": "release_coverage",
                    "purpose": "dataset_purpose",
                    "modalities": "modality",
                },
            )
            # Identifiers and artifact references identify the basic dataset card.
            # More detailed scoped facts require an explicit module review.
            if set(dataset) - {
                "id",
                "name",
                "origin",
                "access",
                "coverage",
                "parent",
                "scale_note",
                "resource",
            }:
                self.require_coverage("datasets", path)
            self.resource_reference(dataset.get("resource"), f"{path}.resource", {"data"})
            self.reference(dataset.get("parent"), "datasets", f"{path}.parent")
            for other in dataset.get("paired_with", []):
                self.reference(other, "datasets", f"{path}.paired_with")
                self.check(
                    other != dataset.get("id"),
                    f"{path}.paired_with",
                    "reference",
                    "Dataset cannot be paired with itself",
                )
            active = {dataset.get("id")}
            parent = dataset.get("parent")
            while parent is not None and parent in self.kinds["datasets"]:
                if parent in active:
                    self.check(False, f"{path}.parent", "reference", "Cyclic dataset parent reference")
                    break
                active.add(parent)
                parent = self.kinds["datasets"][parent].get("parent")
            self.check_scales(dataset.get("scale"), f"{path}.scale")
            subsets = set()
            for j, subset in enumerate(dataset.get("releases", [])):
                where = f"{path}.releases.{j}"
                self.check(
                    subset["subset"] not in subsets, where, "duplicate", "Repeated dataset release subset"
                )
                subsets.add(subset["subset"])
                self.check_terms(subset, where, {"purpose": "dataset_purpose"})
                self.check_release(subset, where, {"data"})
                self.check_scales(subset.get("scale"), f"{where}.scale")

    def validate_components(self):
        for i, component in enumerate(self.groups["components"]):
            path = f"components.{i}"
            self.require_coverage("resources", path)
            self.check_terms(component, path, {"kind": "component_kind"})
            allowed = (
                {"weights"}
                if component["kind"] == "weights"
                else ({"data", "code"} if component["kind"] == "assets" else {"code"})
            )
            self.resource_reference(component.get("resource"), f"{path}.resource", allowed | {"code"})
            self.reference(component.get("model"), "models", f"{path}.model")
            if "release" in component:
                self.check_release(component["release"], f"{path}.release", allowed)

    def validate_models_and_worlds(self):
        overview = self.paper.get("model_overview", {})
        self.check_term(overview.get("delivery"), "delivery", "model_overview.delivery", {})
        techniques = overview.get("inference_acceleration", {}).get("techniques", [])
        delivery_terms = set(self.vocabularies.get("delivery", {}).get("values", {})) - MISSING_TERMS
        self.check(
            not set(techniques) & delivery_terms,
            "model_overview.inference_acceleration.techniques",
            "delivery",
            "Record delivery modes separately from acceleration techniques",
        )
        for i, model in enumerate(self.groups["models"]):
            path = f"models.{i}"
            self.require_coverage("models", path)
            self.check_terms(
                model, path, {"role": "model_role", "generates": "modality", "delivery": "delivery"}
            )
            self.check(
                not set(model.get("inference_acceleration", [])) & delivery_terms,
                f"{path}.inference_acceleration",
                "delivery",
                "Record delivery separately from acceleration techniques",
            )

        for i, world in enumerate(self.groups["worlds"]):
            path = f"worlds.{i}"
            self.require_coverage("worlds", path)
            self.check_terms(
                world,
                path,
                {
                    "state_representation": "state_representation",
                    "observations": "modality",
                    "dynamics": "dynamics_authority",
                    "interaction": "interaction",
                },
            )
            self.reference(world.get("model"), "models", f"{path}.model")
            for j, feedback in enumerate(world.get("feedback", [])):
                self.check_terms(feedback, f"{path}.feedback.{j}", {"signal": "feedback_signal"})
            for j, memory in enumerate(world.get("memory", [])):
                self.check_terms(memory, f"{path}.memory.{j}", {})
            self.check(
                "none" not in world.get("dynamics", []) or len(world["dynamics"]) == 1,
                path,
                "contradiction",
                "No transition and positive dynamics are mutually exclusive for this world",
            )

    def validate_conditions(self):
        for i, proxy in enumerate(self.groups["proxies"]):
            path = f"proxies.{i}"
            self.require_coverage("proxies", path)
            self.check_terms(
                proxy,
                path,
                {"source": "proxy_source", "modalities": "modality", "rendering": "proxy_rendering"},
            )
            self.reference(proxy.get("target"), "models", f"{path}.target")

        seen_conditions = set()
        for i, condition in enumerate(self.paper.get("conditioning", [])):
            path = f"conditioning.{i}"
            self.require_coverage("conditioning", path)
            self.check_terms(
                condition,
                path,
                {"signal": "condition_signal", "role": "condition_role", "stages": "condition_stage"},
            )
            self.reference(condition["target"], "models", f"{path}.target")
            proxy = self.reference(condition.get("proxy"), "proxies", f"{path}.proxy")
            if proxy and proxy.get("target"):
                self.check(
                    proxy["target"] == condition["target"],
                    path,
                    "reference",
                    "Conditioning and proxy target different models",
                )
            # Injection techniques can differ for the same condition. Identical relations should be stored once.
            keys = {
                (
                    condition["target"],
                    condition["signal"],
                    condition.get("role"),
                    stage,
                    condition.get("proxy"),
                    condition.get("injection"),
                )
                for stage in condition["stages"]
            }
            self.check(
                not keys & seen_conditions, path, "duplicate", "Repeated model/condition/stage relation"
            )
            seen_conditions.update(keys)

    def validate_code_usage(self):
        for i, item in enumerate(self.groups["code_usage"]):
            path = f"code_usage.{i}"
            self.require_coverage("code", path)
            self.check_terms(
                item, path, {"role": "code_role", "stages": "code_stage", "origin": "code_origin"}
            )
            for field, kind in [("component", "components"), ("model", "models"), ("world", "worlds")]:
                self.reference(item.get(field), kind, f"{path}.{field}")

    def validate_training(self):
        for i, stage in enumerate(self.groups["stages"]):
            path = f"training.stages.{i}"
            self.require_coverage("training", path)
            self.check_terms(
                stage,
                path,
                {
                    "kind": "training_kind",
                    "methods": "training_method",
                    "parameter_updates": "parameter_update",
                    "data_disclosure": "data_disclosure",
                },
            )
            self.reference(stage["model"], "models", f"{path}.model")
            uses = set()
            data = stage.get("data", [])
            for j, use in enumerate(data):
                where = f"{path}.data.{j}"
                self.check_term(use.get("ratio_basis"), "ratio_basis", f"{where}.ratio_basis", use)
                dataset = self.reference(use["dataset"], "datasets", f"{where}.dataset")
                self.check(
                    (use["dataset"], use.get("subset")) not in uses,
                    where,
                    "duplicate",
                    "Repeated training data use in one stage",
                )
                uses.add((use["dataset"], use.get("subset")))
                if dataset and "subset" in use:
                    subset = next(
                        (s for s in dataset.get("releases", []) if s["subset"] == use["subset"]), None
                    )
                    self.check(subset is not None, f"{where}.subset", "reference", "Unknown dataset subset")
                else:
                    subset = None
                if dataset:
                    purposes = (subset or {}).get("purpose") or dataset.get("purpose", [])
                    self.check(
                        "evaluation" not in purposes or "training" in purposes,
                        where,
                        "contradiction",
                        "An explicitly evaluation-only dataset or subset cannot serve as a training source",
                    )
                if "sampling_ratio" in use:
                    self.check(
                        isfinite(use["sampling_ratio"]),
                        f"{where}.sampling_ratio",
                        "ratio",
                        "Sampling ratio must be finite",
                    )
            if stage.get("sampling_complete"):
                complete = all("sampling_ratio" in use for use in data)
                self.check(
                    complete,
                    f"{path}.data",
                    "ratio",
                    "A complete sampling distribution requires a ratio for each data source",
                )
                if complete and len({use["ratio_basis"] for use in data}) == 1:
                    self.check(
                        isclose(fsum(use["sampling_ratio"] for use in data), 1.0, abs_tol=1e-6),
                        f"{path}.data",
                        "ratio",
                        "Complete sampling distribution with one basis must sum to one",
                    )

    def validate_evaluations(self):
        seen_evaluations = set()
        for i, evaluation in enumerate(self.paper.get("evaluations", [])):
            path = f"evaluations.{i}"
            self.require_coverage("evaluations", path)
            self.check_terms(evaluation, path, {"role": "evaluation_role"})
            bindings = frozenset(
                reference[:3] for reference in evaluation_object_refs(self.paper["id"], evaluation)
            )
            context = (
                tuple(evaluation.get(key) for key in EVALUATION_CONTEXT_FIELDS),
                bindings,
                evaluation["evidence"]["source"],
                evaluation["evidence"]["location"],
            )
            self.check(
                context not in seen_evaluations,
                path,
                "duplicate",
                "Combine comparisons within the same evaluation context",
            )
            seen_evaluations.add(context)
            for j, comparison in enumerate(evaluation.get("comparisons", [])):
                where = f"{path}.comparisons.{j}"
                self.check_terms(comparison, where, {"result_source": "comparison_source"})

    def validate_classification(self):
        if "tasks" in self.paper:
            self.require_coverage("classification", "tasks")
            self.check_term(self.paper["tasks"], "task", "tasks", {})
        if "contributions" in self.paper:
            kinds_seen = Counter(c["kind"] for c in self.paper["contributions"])
            self.check(
                all(n == 1 for n in kinds_seen.values()),
                "contributions",
                "duplicate",
                "Duplicate contribution kind",
            )
            for i, contribution in enumerate(self.paper["contributions"]):
                self.check_terms(contribution, f"contributions.{i}", {"kind": "contribution_kind"})
