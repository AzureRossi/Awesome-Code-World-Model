"""Cross-reference and vocabulary checks for the optional, evidence-scoped facts."""

from math import fsum, isclose

from pydantic import MISSING, ValidationError

from cwm.catalog.fields import source_fields
from cwm.catalog.identifiers import (
    identifier_fields,
    identifier_index,
    identifier_key,
    reference_keys,
    resolve_reference,
)
from cwm.schema.terms.schema import Vocabularies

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


def affected_evaluations(papers, before, after):
    """Identify other works whose evaluations use a revised dataset or protocol."""
    owner = before.get("id")
    changed = set()
    for kind in ("benchmark", "dataset"):
        current = {row["id"]: row for row in technical(after).get(kind + "s", [])}
        for row in technical(before).get(kind + "s", []):
            if current.get(row["id"]) != row:
                changed.add((kind, owner, row["id"]))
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
    targets = {
        (kind, paper["id"], row["id"])
        for kind in ("benchmark", "dataset")
        for paper in papers
        for row in technical(paper).get(kind + "s", [])
    }
    for paper in papers:
        for i, evaluation in enumerate(technical(paper).get("evaluations", [])):
            seen = set()
            for kind, owner, identifier, field in evaluation_object_refs(paper["id"], evaluation):
                target = (kind, owner, identifier)
                path = f"technical_details.evaluations.{i}.{field}"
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
        for i, evaluation in enumerate(technical(paper).get("evaluations", [])):
            seen = {}
            for j, comparison in enumerate(evaluation.get("comparisons", [])):
                path = f"technical_details.evaluations.{i}.comparisons.{j}"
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

    try:
        source = Vocabularies.model_validate(vocabularies)
    except ValidationError as exc:
        for error in exc.errors(include_url=False, include_input=False):
            yield ".".join(map(str, error["loc"])), "vocabulary", error["msg"]
        return
    used = {}
    for field in source_fields().values():
        if name := field.get("vocabulary"):
            used.setdefault(name, set()).update(field.get("options", ()))
    for name in sorted(set(used) | set(source.vocabularies)):
        vocabulary = source.vocabularies.get(name)
        if not vocabulary or used.get(name) != set(vocabulary.values):
            yield f"vocabularies.{name}", "vocabulary", "Schema options and documented term IDs differ"
    for name, vocabulary in source.vocabularies.items():
        field = f"vocabularies.{name}"
        values = vocabulary.values
        aliases = {} if vocabulary.aliases is MISSING else vocabulary.aliases
        parents = {} if vocabulary.parents is MISSING else vocabulary.parents
        for key in ("definitions", "examples", "includes", "excludes"):
            descriptions = getattr(vocabulary, key)
            if descriptions is not MISSING and not set(descriptions) <= values.keys():
                yield field, "vocabulary", f"Unknown term in {key}"
        if set(values) & set(aliases):
            yield field, "vocabulary", "Canonical and alias IDs must be disjoint"
        for term in aliases:
            if resolve_term(vocabularies["vocabularies"][name], term) is None:
                yield field, "vocabulary", f"Unresolved or cyclic alias: {term}"
        for child, parent in parents.items():
            if not {child, parent} <= values.keys() or {child, parent} & MISSING_TERMS:
                yield field, "vocabulary", f"Invalid hierarchy edge: {child} → {parent}"
            seen = {child}
            node = parent
            while node in parents:
                if node in seen:
                    yield field, "vocabulary", f"Cyclic hierarchy at {node}"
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
        yield "task_groups", "vocabulary", "Each task must occur in one unique task group"


def validate_facts(paper, vocabularies, check, strict=True):
    """Called after the source schema check."""
    validation = FactValidation(paper, vocabularies, check, strict)
    validation.validate()


class FactValidation:
    """Validate related facts and evidence within a single paper."""

    def __init__(self, paper, vocabularies, check, strict=True):
        self.paper = paper
        self.details = technical(paper)
        self.vocabularies = vocabularies.get("vocabularies", {})
        self.strict = strict
        self.coverage = paper.get("module_coverage", {})
        self.check = check
        self.groups = {
            name: paper.get(name, []) if name in ("resources", "components") else self.details.get(name, [])
            for name in (
                "datasets",
                "resources",
                "models",
                "components",
                "world_states",
                "proxies",
                "code_usage",
                "benchmarks",
            )
        }
        self.groups["stages"] = self.details.get("training", {}).get("stages", [])
        self.kinds = {}

    def validate(self):
        self.validate_terms()
        self.index_objects()
        self.validate_resources()
        self.validate_datasets()
        self.validate_components()
        self.validate_models_and_world_states()
        self.validate_conditions()
        self.validate_code_usage()
        self.validate_training()
        self.validate_evaluations()
        self.validate_classification()
        self.validate_technical_details()

    def check_term(self, value, path):
        if value is None:
            return
        values = value if isinstance(value, list) else [value]
        self.check(
            not set(values) & MISSING_TERMS or len(values) == 1,
            path,
            "contradiction",
            "A missing state cannot coexist with other values for the same field",
        )

    def validate_terms(self):
        fields = source_fields()

        def walk(value, path="", location=""):
            if isinstance(value, dict):
                for key, child in value.items():
                    field = f"{path}.{key}" if path else key
                    where = f"{location}.{key}" if location else key
                    if fields.get(field, {}).get("vocabulary"):
                        self.check_term(child, where)
                    else:
                        walk(child, field, where)
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    walk(item, path, f"{location}.{i}")

        walk(self.paper)

    def require_coverage(self, module, path):
        status = self.coverage.get(module, {}).get("status")
        if self.strict:
            self.check(
                status in ("partial", "reviewed"),
                path,
                "coverage",
                f"Published {module} facts require partial or reviewed module coverage",
            )

    def reference(self, identifier, target_kind, path):
        if identifier is None:
            return None
        item = self.kinds[target_kind].get(identifier)
        self.check(item is not None, path, "reference", f"Unknown {target_kind} ID: {identifier}")
        return item

    def check_scales(self, records, path):
        if records is None:
            return
        keys = set()
        for i, scale in enumerate(records):
            where = f"{path}.{i}"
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
        self.resource_reference(record.get("resource"), f"{path}.resource", allowed)
        if "released_on" in record and record.get("evidence"):
            self.check(
                record["released_on"] <= max(e["checked"] for e in evidence_rows(record["evidence"])),
                f"{path}.released_on",
                "date",
                "Release date is later than its evidence check",
            )
        if self.strict and any(k in record for k in ("released", "plan", "released_on")):
            self.check(
                "evidence" in record, path, "evidence", "Published release facts require direct evidence"
            )

    def index_objects(self):
        objects = {}
        for kind, group in self.groups.items():
            self.kinds[kind] = {}
            for i, item in enumerate(group):
                if "id" not in item:
                    continue
                identifier = item["id"]
                prefix = "" if kind in ("resources", "components") else "technical_details."
                path = f"{prefix}{'training.stages' if kind == 'stages' else kind}.{i}.id"
                self.check(identifier not in objects, path, "duplicate", f"Duplicate object ID: {identifier}")
                objects[identifier] = kind
                self.kinds[kind][identifier] = item

    def validate_resources(self):
        for i, resource in enumerate(self.groups["resources"]):
            path = f"resources.{i}"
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
            path = f"technical_details.datasets.{i}"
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
                "taxonomy",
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
                self.check_release(subset, where, {"data"})
                self.check_scales(subset.get("scale"), f"{where}.scale")

    def validate_components(self):
        for i, component in enumerate(self.groups["components"]):
            path = f"components.{i}"
            self.require_coverage("resources", path)
            allowed = (
                {"weights"}
                if component["kind"] == "weights"
                else ({"data", "code"} if component["kind"] == "assets" else {"code"})
            )
            self.resource_reference(component.get("resource"), f"{path}.resource", allowed | {"code"})
            self.reference(component.get("model"), "models", f"{path}.model")
            if "release" in component:
                self.check_release(component["release"], f"{path}.release", allowed)

    def validate_models_and_world_states(self):
        for i, model in enumerate(self.groups["models"]):
            self.require_coverage("models", f"technical_details.models.{i}")

        for i, state in enumerate(self.groups["world_states"]):
            path = f"technical_details.world_states.{i}"
            self.require_coverage("world_states", path)
            for model in state.get("models", []):
                self.reference(model, "models", f"{path}.models")
            dynamics = state.get("dynamics", [])
            self.check(
                "none" not in dynamics or len(dynamics) == 1,
                path + ".dynamics",
                "contradiction",
                "No transition and positive dynamics are mutually exclusive for this state",
            )
            self.check(
                "none" not in dynamics
                or state.get("stochasticity") in (None, "unknown", "not_reported", "not_applicable"),
                path + ".stochasticity",
                "contradiction",
                "A state without transitions has no transition stochasticity",
            )
            if self.strict and set(state) - {
                "id",
                "scope",
                "note",
                "evidence",
                "observability",
                "persistence",
                "feedback",
            }:
                self.check("evidence" in state, path, "evidence", "World state facts need direct evidence")
            observations = state.get("observability", [])
            self.check(
                len({(row["observer"], row.get("model"), row.get("scope")) for row in observations})
                == len(observations),
                path + ".observability",
                "duplicate",
                "Record one access fact per observer and scope",
            )
            for j, observation in enumerate(observations):
                where = f"{path}.observability.{j}"
                self.reference(observation.get("model"), "models", where + ".model")
                if self.strict:
                    self.check(
                        "evidence" in observation or "evidence" in state,
                        where,
                        "evidence",
                        "Observer-specific state access needs evidence",
                    )
            persistence_rows = state.get("persistence", [])
            self.check(
                len({(row["scope"], row.get("boundary")) for row in persistence_rows})
                == len(persistence_rows),
                path + ".persistence",
                "duplicate",
                "Record one set of persistence facts per boundary",
            )
            for j, persistence in enumerate(persistence_rows):
                where = f"{path}.persistence.{j}"
                self.check(
                    bool({"offscreen_retained", "offscreen_evolves"} & persistence.keys()),
                    where,
                    "required",
                    "Record at least one persistence property",
                )
                if self.strict:
                    self.check(
                        "evidence" in persistence or "evidence" in state,
                        where,
                        "evidence",
                        "Persistence properties need evidence",
                    )
                self.check(
                    persistence.get("offscreen_retained") is not False
                    or persistence.get("offscreen_evolves") is not True,
                    where,
                    "contradiction",
                    "A discarded offscreen entity cannot continue evolving in the same configuration",
                )

            for j, feedback in enumerate(state.get("feedback", [])):
                if self.strict:
                    self.check(
                        "evidence" in feedback or "evidence" in state,
                        f"{path}.feedback.{j}",
                        "evidence",
                        "Feedback needs scoped evidence",
                    )

    def validate_conditions(self):
        video = self.details.get("video_generation", {})
        configs = video.get("configurations", [])
        configurations = {row["id"]: row for row in configs if "id" in row}
        for i, proxy in enumerate(self.groups["proxies"]):
            path = f"technical_details.proxies.{i}"
            self.require_coverage("proxies", path)
            if self.strict:
                self.check(
                    bool(set(proxy) - {"id", "note", "evidence"}),
                    path,
                    "required",
                    "Supply a documented proxy fact",
                )
                self.check("evidence" in proxy, path, "evidence", "Proxy facts need direct evidence")
            self.reference(proxy.get("model"), "models", f"{path}.model")
            for state in proxy.get("world_states", []):
                self.reference(state, "world_states", f"{path}.world_states")

        seen_conditions = set()
        for i, condition in enumerate(self.details.get("conditioning", [])):
            path = f"technical_details.conditioning.{i}"
            self.require_coverage("conditioning", path)
            self.reference(condition["target"], "models", f"{path}.target")
            self.reference(condition.get("proxy"), "proxies", f"{path}.proxy")
            self.reference(condition.get("source_model"), "models", f"{path}.source_model")
            self.check(
                not {"source_model", "proxy"} <= condition.keys(),
                path,
                "contradiction",
                "Use the proxy's source model for a proxy relation; source_model is for direct model signals.",
            )
            if "configuration" in condition:
                config = configurations.get(condition["configuration"])
                self.check(
                    config is not None, path + ".configuration", "reference", "Unknown video configuration ID"
                )
                if config:
                    effective_models = config.get("models") or video.get("models", [])
                    self.check(
                        not effective_models or condition["target"] in effective_models,
                        path + ".configuration",
                        "reference",
                        "Configuration must include the target model",
                    )
            if self.strict:
                self.check(
                    "evidence" in condition, path, "evidence", "Conditioning facts need direct evidence"
                )
            # Order of multi-select methods and explanatory prose do not identify a different relation.
            keys = {
                (
                    condition["target"],
                    condition["signal"],
                    condition.get("role"),
                    stage,
                    condition.get("proxy"),
                    condition.get("source_model"),
                    condition.get("timing"),
                    frozenset(condition.get("injection_methods", [])),
                    condition.get("configuration"),
                )
                for stage in condition["stages"]
            }
            self.check(
                not keys & seen_conditions, path, "duplicate", "Repeated model/condition/stage relation"
            )
            seen_conditions.update(keys)

    def validate_code_usage(self):
        for i, item in enumerate(self.groups["code_usage"]):
            path = f"technical_details.code_usage.{i}"
            self.require_coverage("code", path)
            if self.strict:
                self.check("evidence" in item, path, "evidence", "Code usage needs scoped evidence")
            for field, kind in [
                ("component", "components"),
                ("model", "models"),
                ("world_state", "world_states"),
                ("proxy", "proxies"),
            ]:
                self.reference(item.get(field), kind, f"{path}.{field}")

    def validate_training(self):
        training = self.details.get("training", {})
        if training:
            self.require_coverage("training", "technical_details.training")
        if self.strict and training.get("status") == "training_free":
            self.check(
                "evidence" in training,
                "technical_details.training.status",
                "evidence",
                "Training-free status requires affirmative evidence.",
            )
        if training.get("status") in ("not_applicable", "training_free", "not_reported", "unknown"):
            self.check(
                not training.get("stages") and not training.get("reported_methods"),
                "technical_details.training",
                "contradiction",
                "A status denying or leaving training unknown cannot declare training stages or methods",
            )
        for i, stage in enumerate(self.groups["stages"]):
            path = f"technical_details.training.stages.{i}"
            self.require_coverage("training", path)
            updates = stage.get("parameter_updates_by_model", [])
            by_model = {row["model"]: row["methods"] for row in updates}
            for model in stage["models"]:
                target = self.reference(model, "models", f"{path}.models")
                methods = by_model.get(model, [])
                self.check(
                    not target or target.get("frozen") is not True or methods == ["frozen"],
                    f"{path}.models",
                    "contradiction",
                    "A globally frozen model can participate only with an explicit frozen stage update",
                )
                self.check(
                    "frozen" not in methods or methods == ["frozen"],
                    f"{path}.parameter_updates_by_model",
                    "contradiction",
                    "A frozen model cannot simultaneously have parameter updates",
                )
            self.check(
                len(by_model) == len(updates),
                path,
                "duplicate",
                "Record one parameter update per model",
            )
            for update in updates:
                self.check(
                    update["model"] in stage["models"],
                    path,
                    "reference",
                    "Parameter update must reference a model participating in this stage",
                )

            uses = set()
            data = stage.get("data", [])
            for j, use in enumerate(data):
                where = f"{path}.data.{j}"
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
        for i, benchmark in enumerate(self.groups["benchmarks"]):
            if {"stages", "reference_basis", "outputs", "scale"} & benchmark.keys():
                self.require_coverage("evaluations", f"technical_details.benchmarks.{i}")
            self.check_scales(benchmark.get("scale"), f"technical_details.benchmarks.{i}.scale")
        seen_evaluations = set()
        for i, evaluation in enumerate(self.details.get("evaluations", [])):
            path = f"technical_details.evaluations.{i}"
            self.require_coverage("evaluations", path)
            if self.strict and evaluation.get("generalization"):
                self.check(
                    evaluation.get("role") == "used",
                    path + ".generalization",
                    "context",
                    "Generalization settings require an actual experiment",
                )
            bindings = frozenset(
                reference[:3] for reference in evaluation_object_refs(self.paper["id"], evaluation)
            )
            context = (
                tuple(evaluation.get(key) for key in EVALUATION_CONTEXT_FIELDS),
                bindings,
                tuple((row["source"], row["location"]) for row in evidence_rows(evaluation["evidence"])),
                frozenset(evaluation.get("models", [])),
            )
            self.check(
                context not in seen_evaluations,
                path,
                "duplicate",
                "Combine comparisons within the same evaluation context",
            )
            seen_evaluations.add(context)
            for model in evaluation.get("models", []):
                self.reference(model, "models", f"{path}.models")

    def validate_classification(self):
        if "tasks" in self.paper:
            self.require_coverage("classification", "tasks")
        if track := self.paper.get("track"):
            self.check(
                track["primary"] not in track.get("secondary", []),
                "track.secondary",
                "duplicate",
                "The primary track cannot also be secondary",
            )

    def validate_technical_details(self):
        details = self.details
        video = details.get("video_generation", {})
        configs = video.get("configurations", [])
        specific = set(video) - {"configurations"} or any(set(c) - {"delivery"} for c in configs)
        if specific or any(
            k in details
            for k in ("agentic_construction", "simulation", "reconstruction", "frameworks", "memory")
        ):
            self.require_coverage("technical_details", "technical_details")
        delivery_terms = set(self.vocabularies.get("delivery", {}).get("values", {})) - MISSING_TERMS
        config_ids = [config["id"] for config in configs if "id" in config]
        self.check(
            len(config_ids) == len(set(config_ids)),
            "technical_details.video_generation.configurations",
            "duplicate",
            "Video configuration IDs must be unique",
        )
        for i, acceleration in enumerate(details.get("acceleration", [])):
            path = f"technical_details.acceleration.{i}"
            if set(acceleration) - {"supported", "note", "techniques", "evidence"}:
                self.require_coverage("technical_details", path)
            self.check(
                not set(acceleration.get("techniques", [])) & delivery_terms,
                path,
                "delivery",
                "Record delivery separately from acceleration techniques",
            )
            for identifier in acceleration.get("video_configurations", []):
                self.check(
                    identifier in config_ids,
                    path + ".video_configurations",
                    "reference",
                    "Unknown video configuration ID",
                )
        for name in ("video_generation", "agentic_construction"):
            for model in details.get(name, {}).get("models", []):
                self.reference(model, "models", f"technical_details.{name}.models")
        for name in ("memory", "acceleration", "simulation", "reconstruction"):
            for i, row in enumerate(details.get(name, [])):
                for kind in ("models", "world_states"):
                    for identifier in row.get(kind, []):
                        self.reference(identifier, kind, f"technical_details.{name}.{i}.{kind}")
        for i, config in enumerate(configs):
            for model in config.get("models", []):
                self.reference(
                    model, "models", f"technical_details.video_generation.configurations.{i}.models"
                )
                self.check(
                    not video.get("models") or model in video["models"],
                    "technical_details.video_generation.configurations",
                    "reference",
                    "Configuration model must belong to video generation",
                )
