"""Validate facts, evidence and module coverage within one paper."""

from math import fsum, isclose

from pydantic import MISSING

from cwm.catalog.coverage import review_module
from cwm.catalog.fields import vocabulary_paths
from cwm.catalog.records import (
    EVALUATION_CONTEXT_FIELDS,
    MISSING_TERMS,
    evaluation_object_refs,
    evidence_rows,
)
from cwm.schema import DraftPaper, Paper
from cwm.schema.common import SourceModel
from cwm.schema.details import TechnicalDetails, VideoGeneration


def rows(value):
    return () if value is MISSING else value


class PaperChecks:
    """Validate related facts and evidence within a single paper."""

    def __init__(self, paper: Paper | DraftPaper, vocabularies, check, strict=True):
        self.paper = paper
        self.details = TechnicalDetails() if paper.technical_details is MISSING else paper.technical_details
        self.video = (
            VideoGeneration() if self.details.video_generation is MISSING else self.details.video_generation
        )
        self.vocabularies = vocabularies.get("vocabularies", {})
        self.strict = strict
        self.coverage = paper.module_coverage
        self.check = check
        training = self.details.training
        self.groups = {
            "resources": rows(paper.resources),
            "components": rows(paper.components),
            "datasets": rows(self.details.datasets),
            "models": rows(self.details.models),
            "world_states": rows(self.details.world_states),
            "proxies": rows(self.details.proxies),
            "code_usage": rows(self.details.code_usage),
            "benchmarks": rows(self.details.benchmarks),
            "stages": () if training is MISSING else rows(training.stages),
        }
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
        fields = vocabulary_paths()

        def walk(value, path="", location=""):
            if isinstance(value, SourceModel):
                for key in value.present_fields:
                    child = getattr(value, key)
                    field = f"{path}.{key}" if path else key
                    where = f"{location}.{key}" if location else key
                    if field in fields:
                        self.check_term(child, where)
                    else:
                        walk(child, field, where)
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    walk(item, path, f"{location}.{i}")

        walk(self.paper)

    def require_coverage(self, path):
        if self.strict:
            module = review_module(path)
            scope = getattr(self.coverage, module, MISSING)
            self.check(
                scope is not MISSING and scope.status in ("partial", "reviewed"),
                path,
                "coverage",
                f"Published {module} facts require partial or reviewed module coverage",
            )

    def reference(self, identifier, target_kind, path):
        if identifier is MISSING or identifier is None:
            return None
        item = self.kinds[target_kind].get(identifier)
        self.check(item is not None, path, "reference", f"Unknown {target_kind} ID: {identifier}")
        return item

    def check_scales(self, records, path):
        if records is MISSING:
            return
        keys = set()
        for i, scale in enumerate(records):
            where = f"{path}.{i}"
            if scale.qualifier == "range":
                self.check(scale.minimum <= scale.maximum, where, "scale", "Scale minimum exceeds maximum")
            key = (scale.unit, scale.scope, scale.purpose)
            self.check(
                key not in keys, where, "duplicate", "Use a single measure per unit, scope and purpose"
            )
            keys.add(key)

    def resource_reference(self, identifier, path, allowed):
        item = self.reference(identifier, "resources", path)
        if item is not None:
            self.check(
                item.kind in allowed,
                path,
                "reference",
                f"Resource kind must be one of {', '.join(sorted(allowed))}",
            )
        return item

    def check_release(self, record, path, allowed):
        self.resource_reference(record.resource, f"{path}.resource", allowed)
        if record.released_on is not MISSING and record.evidence is not MISSING:
            self.check(
                record.released_on <= max(e.checked for e in evidence_rows(record.evidence)),
                f"{path}.released_on",
                "date",
                "Release date is later than its evidence check",
            )
        if self.strict and any(k in record.present_fields for k in ("released", "plan", "released_on")):
            self.check(
                record.evidence is not MISSING,
                path,
                "evidence",
                "Published release facts require direct evidence",
            )

    def index_objects(self):
        objects = set()
        for kind, group in self.groups.items():
            self.kinds[kind] = {}
            for i, item in enumerate(group):
                if "id" not in item.present_fields:
                    continue
                identifier = item.id
                prefix = "" if kind in ("resources", "components") else "technical_details."
                path = f"{prefix}{'training.stages' if kind == 'stages' else kind}.{i}.id"
                self.check(identifier not in objects, path, "duplicate", f"Duplicate object ID: {identifier}")
                objects.add(identifier)
                self.kinds[kind][identifier] = item

    def validate_resources(self):
        for i, resource in enumerate(self.groups["resources"]):
            path = f"resources.{i}"
            if any(k in resource.present_fields for k in ("role", "reachability")):
                self.require_coverage(path)
                if self.strict:
                    self.check(
                        resource.evidence is not MISSING,
                        path,
                        "evidence",
                        "Repository ownership and reachability require direct evidence",
                    )

    def validate_datasets(self):
        for i, dataset in enumerate(self.groups["datasets"]):
            path = f"technical_details.datasets.{i}"
            # Identifiers and artifact references identify the basic dataset card.
            # More detailed scoped facts require an explicit module review.
            if dataset.present_fields - {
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
                self.require_coverage(path)
            self.resource_reference(dataset.resource, f"{path}.resource", {"data"})
            self.reference(dataset.parent, "datasets", f"{path}.parent")
            for other in rows(dataset.paired_with):
                self.reference(other, "datasets", f"{path}.paired_with")
                self.check(
                    other != dataset.id,
                    f"{path}.paired_with",
                    "reference",
                    "Dataset cannot be paired with itself",
                )
            active = {dataset.id}
            parent = dataset.parent
            while parent in self.kinds["datasets"]:
                if parent in active:
                    self.check(False, f"{path}.parent", "reference", "Cyclic dataset parent reference")
                    break
                active.add(parent)
                parent = self.kinds["datasets"][parent].parent
            self.check_scales(dataset.scale, f"{path}.scale")
            subsets = set()
            for j, subset in enumerate(rows(dataset.releases)):
                where = f"{path}.releases.{j}"
                self.check(
                    subset.subset not in subsets, where, "duplicate", "Repeated dataset release subset"
                )
                subsets.add(subset.subset)
                self.check_release(subset, where, {"data"})
                self.check_scales(subset.scale, f"{where}.scale")

    def validate_components(self):
        for i, component in enumerate(self.groups["components"]):
            path = f"components.{i}"
            self.require_coverage(path)
            allowed = (
                {"weights"}
                if component.kind == "weights"
                else ({"data", "code"} if component.kind == "assets" else {"code"})
            )
            self.resource_reference(component.resource, f"{path}.resource", allowed | {"code"})
            self.reference(component.model, "models", f"{path}.model")
            if component.release is not MISSING:
                self.check_release(component.release, f"{path}.release", allowed)

    def validate_models_and_world_states(self):
        for i, model in enumerate(self.groups["models"]):
            self.require_coverage(f"technical_details.models.{i}")

        for i, state in enumerate(self.groups["world_states"]):
            path = f"technical_details.world_states.{i}"
            self.require_coverage(path)
            for model in rows(state.models):
                self.reference(model, "models", f"{path}.models")
            dynamics = rows(state.dynamics)
            self.check(
                "none" not in dynamics or len(dynamics) == 1,
                path + ".dynamics",
                "contradiction",
                "No transition and positive dynamics are mutually exclusive for this state",
            )
            self.check(
                "none" not in dynamics
                or state.stochasticity in (MISSING, "unknown", "not_reported", "not_applicable"),
                path + ".stochasticity",
                "contradiction",
                "A state without transitions has no transition stochasticity",
            )
            if self.strict and state.present_fields - {
                "id",
                "scope",
                "note",
                "evidence",
                "observability",
                "persistence",
                "feedback",
            }:
                self.check(
                    state.evidence is not MISSING, path, "evidence", "World state facts need direct evidence"
                )
            observations = rows(state.observability)
            self.check(
                len({(row.observer, row.model, row.scope) for row in observations}) == len(observations),
                path + ".observability",
                "duplicate",
                "Record one access fact per observer and scope",
            )
            for j, observation in enumerate(observations):
                where = f"{path}.observability.{j}"
                self.reference(observation.model, "models", where + ".model")
                if self.strict:
                    self.check(
                        observation.evidence is not MISSING or state.evidence is not MISSING,
                        where,
                        "evidence",
                        "Observer-specific state access needs evidence",
                    )
            persistence_rows = rows(state.persistence)
            self.check(
                len({(row.scope, row.boundary) for row in persistence_rows}) == len(persistence_rows),
                path + ".persistence",
                "duplicate",
                "Record one set of persistence facts per boundary",
            )
            for j, persistence in enumerate(persistence_rows):
                where = f"{path}.persistence.{j}"
                self.check(
                    bool({"offscreen_retained", "offscreen_evolves"} & persistence.present_fields),
                    where,
                    "required",
                    "Record at least one persistence property",
                )
                if self.strict:
                    self.check(
                        persistence.evidence is not MISSING or state.evidence is not MISSING,
                        where,
                        "evidence",
                        "Persistence properties need evidence",
                    )
                self.check(
                    persistence.offscreen_retained is not False or persistence.offscreen_evolves is not True,
                    where,
                    "contradiction",
                    "A discarded offscreen entity cannot continue evolving in the same configuration",
                )

            for j, feedback in enumerate(rows(state.feedback)):
                if self.strict:
                    self.check(
                        feedback.evidence is not MISSING or state.evidence is not MISSING,
                        f"{path}.feedback.{j}",
                        "evidence",
                        "Feedback needs scoped evidence",
                    )

    def validate_conditions(self):
        video = self.video
        configs = rows(video.configurations)
        configurations = {row.id: row for row in configs if "id" in row.present_fields}
        for i, proxy in enumerate(self.groups["proxies"]):
            path = f"technical_details.proxies.{i}"
            self.require_coverage(path)
            if self.strict:
                self.check(
                    bool(proxy.present_fields - {"id", "note", "evidence"}),
                    path,
                    "required",
                    "Supply a documented proxy fact",
                )
                self.check(
                    proxy.evidence is not MISSING, path, "evidence", "Proxy facts need direct evidence"
                )
            self.reference(proxy.model, "models", f"{path}.model")
            for state in rows(proxy.world_states):
                self.reference(state, "world_states", f"{path}.world_states")

        seen_conditions = set()
        for i, condition in enumerate(rows(self.details.conditioning)):
            path = f"technical_details.conditioning.{i}"
            self.require_coverage(path)
            self.reference(condition.target, "models", f"{path}.target")
            self.reference(condition.proxy, "proxies", f"{path}.proxy")
            self.reference(condition.source_model, "models", f"{path}.source_model")
            self.check(
                not {"source_model", "proxy"} <= condition.present_fields,
                path,
                "contradiction",
                "Use the proxy's source model for a proxy relation; source_model is for direct model signals.",
            )
            if "configuration" in condition.present_fields:
                config = configurations.get(condition.configuration)
                self.check(
                    config is not None, path + ".configuration", "reference", "Unknown video configuration ID"
                )
                if config:
                    effective_models = rows(config.models) or rows(video.models)
                    self.check(
                        not effective_models or condition.target in effective_models,
                        path + ".configuration",
                        "reference",
                        "Configuration must include the target model",
                    )
            if self.strict:
                self.check(
                    condition.evidence is not MISSING,
                    path,
                    "evidence",
                    "Conditioning facts need direct evidence",
                )
            # Order of multi-select methods and explanatory prose do not identify a different relation.
            keys = {
                (
                    condition.target,
                    condition.signal,
                    condition.role,
                    stage,
                    condition.proxy,
                    condition.source_model,
                    condition.timing,
                    frozenset(rows(condition.injection_methods)),
                    condition.configuration,
                )
                for stage in condition.stages
            }
            self.check(
                not keys & seen_conditions, path, "duplicate", "Repeated model/condition/stage relation"
            )
            seen_conditions.update(keys)

    def validate_code_usage(self):
        for i, item in enumerate(self.groups["code_usage"]):
            path = f"technical_details.code_usage.{i}"
            self.require_coverage(path)
            if self.strict:
                self.check(item.evidence is not MISSING, path, "evidence", "Code usage needs scoped evidence")
            for field, kind in [
                ("component", "components"),
                ("model", "models"),
                ("world_state", "world_states"),
                ("proxy", "proxies"),
            ]:
                self.reference(getattr(item, field), kind, f"{path}.{field}")

    def validate_training(self):
        training = self.details.training
        if training is MISSING:
            return
        self.require_coverage("technical_details.training")
        if self.strict and training.status == "training_free":
            self.check(
                training.evidence is not MISSING,
                "technical_details.training.status",
                "evidence",
                "Training-free status requires affirmative evidence.",
            )
        if training.status in ("not_applicable", "training_free", "not_reported", "unknown"):
            self.check(
                not rows(training.stages) and not rows(training.reported_methods),
                "technical_details.training",
                "contradiction",
                "A status denying or leaving training unknown cannot declare training stages or methods",
            )
        for i, stage in enumerate(self.groups["stages"]):
            path = f"technical_details.training.stages.{i}"
            updates = rows(stage.parameter_updates_by_model)
            by_model = {row.model: row.methods for row in updates}
            for model in stage.models:
                target = self.reference(model, "models", f"{path}.models")
                methods = by_model.get(model, [])
                self.check(
                    not target or target.frozen is not True or methods == ["frozen"],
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
                    update.model in stage.models,
                    path,
                    "reference",
                    "Parameter update must reference a model participating in this stage",
                )

            uses = set()
            data = rows(stage.data)
            for j, use in enumerate(data):
                where = f"{path}.data.{j}"
                dataset = self.reference(use.dataset, "datasets", f"{where}.dataset")
                self.check(
                    (use.dataset, use.subset) not in uses,
                    where,
                    "duplicate",
                    "Repeated training data use in one stage",
                )
                uses.add((use.dataset, use.subset))
                if dataset and "subset" in use.present_fields:
                    subset = next((s for s in rows(dataset.releases) if s.subset == use.subset), None)
                    self.check(subset is not None, f"{where}.subset", "reference", "Unknown dataset subset")
                else:
                    subset = None
                if dataset:
                    purposes = (
                        subset.purpose if subset and subset.purpose is not MISSING else rows(dataset.purpose)
                    )
                    self.check(
                        "evaluation" not in purposes or "training" in purposes,
                        where,
                        "contradiction",
                        "An explicitly evaluation-only dataset or subset cannot serve as a training source",
                    )
            if stage.sampling_complete is True:
                complete = all("sampling_ratio" in use.present_fields for use in data)
                self.check(
                    complete,
                    f"{path}.data",
                    "ratio",
                    "A complete sampling distribution requires a ratio for each data source",
                )
                if complete and len({use.ratio_basis for use in data}) == 1:
                    self.check(
                        isclose(fsum(use.sampling_ratio for use in data), 1.0, abs_tol=1e-6),
                        f"{path}.data",
                        "ratio",
                        "Complete sampling distribution with one basis must sum to one",
                    )

    def validate_evaluations(self):
        for i, benchmark in enumerate(self.groups["benchmarks"]):
            if {"stages", "reference_basis", "outputs", "scale"} & benchmark.present_fields:
                self.require_coverage(f"technical_details.benchmarks.{i}")
            self.check_scales(benchmark.scale, f"technical_details.benchmarks.{i}.scale")
        seen_evaluations = set()
        for i, evaluation in enumerate(rows(self.details.evaluations)):
            path = f"technical_details.evaluations.{i}"
            self.require_coverage(path)
            if self.strict and evaluation.generalization is not MISSING:
                self.check(
                    evaluation.role == "used",
                    path + ".generalization",
                    "context",
                    "Generalization settings require an actual experiment",
                )
            bindings = frozenset(
                reference[:3] for reference in evaluation_object_refs(self.paper.id, evaluation.model_dump())
            )
            context = (
                tuple(getattr(evaluation, key) for key in EVALUATION_CONTEXT_FIELDS),
                bindings,
                tuple((row.source, row.location) for row in evidence_rows(evaluation.evidence)),
                frozenset(rows(evaluation.models)),
            )
            self.check(
                context not in seen_evaluations,
                path,
                "duplicate",
                "Combine comparisons within the same evaluation context",
            )
            seen_evaluations.add(context)
            for model in rows(evaluation.models):
                self.reference(model, "models", f"{path}.models")

    def validate_classification(self):
        if self.paper.tasks is not MISSING:
            self.require_coverage("tasks")
        if (track := self.paper.track) is not MISSING:
            self.check(
                track.primary not in rows(track.secondary),
                "track.secondary",
                "duplicate",
                "The primary track cannot also be secondary",
            )

    def validate_technical_details(self):
        details = self.details
        video = self.video
        configs = rows(video.configurations)
        specific = video.present_fields - {"configurations"} or any(
            c.present_fields - {"delivery"} for c in configs
        )
        if specific or any(
            k in details.present_fields
            for k in ("agentic_construction", "simulation", "reconstruction", "frameworks", "memory")
        ):
            self.require_coverage("technical_details")
        delivery_terms = set(self.vocabularies.get("delivery", {}).get("values", {})) - MISSING_TERMS
        config_ids = [config.id for config in configs if "id" in config.present_fields]
        self.check(
            len(config_ids) == len(set(config_ids)),
            "technical_details.video_generation.configurations",
            "duplicate",
            "Video configuration IDs must be unique",
        )
        for i, acceleration in enumerate(rows(details.acceleration)):
            path = f"technical_details.acceleration.{i}"
            if acceleration.present_fields - {"supported", "note", "techniques", "evidence"}:
                self.require_coverage(path)
            self.check(
                not set(rows(acceleration.techniques)) & delivery_terms,
                path,
                "delivery",
                "Record delivery separately from acceleration techniques",
            )
            for identifier in rows(acceleration.video_configurations):
                self.check(
                    identifier in config_ids,
                    path + ".video_configurations",
                    "reference",
                    "Unknown video configuration ID",
                )
        for name in ("video_generation", "agentic_construction"):
            for model in rows(getattr(getattr(details, name), "models", MISSING)):
                self.reference(model, "models", f"technical_details.{name}.models")
        for name in ("memory", "acceleration", "simulation", "reconstruction"):
            for i, row in enumerate(rows(getattr(details, name))):
                for kind in ("models", "world_states"):
                    for identifier in rows(getattr(row, kind, MISSING)):
                        self.reference(identifier, kind, f"technical_details.{name}.{i}.{kind}")
        for i, config in enumerate(configs):
            for model in rows(config.models):
                self.reference(
                    model, "models", f"technical_details.video_generation.configurations.{i}.models"
                )
                self.check(
                    not rows(video.models) or model in video.models,
                    "technical_details.video_generation.configurations",
                    "reference",
                    "Configuration model must belong to video generation",
                )
