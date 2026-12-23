"""Module review coverage and the source facts that a review covers."""

from typing import get_args

from cwm.catalog.format_papers import same_values
from cwm.schema.common import ModuleStatus
from cwm.schema.details import REPORTED_FIELDS

# Primary source fields for each module. Coverage remains independent from
# whether any of these optional facts have been extracted.
MODULE_FIELDS = {
    "bibliography": (
        "title",
        "short_title",
        "authors",
        "institutions",
        "published",
        "date_basis",
        "abstract",
        "identifiers",
        "publications",
        "relations",
    ),
    "classification": ("tldr", "tasks", "domains", "track", "contributions"),
    "resources": ("resources", "resources_checked", "resources_note", "components"),
    "datasets": ("technical_details.datasets",),
    "models": ("technical_details.models", "technical_details.base_model_names"),
    "technical_details": tuple(
        "technical_details." + field
        for field in (
            "code_roles",
            "world_representation",
            "refinement_signals",
            "interaction",
            "evaluation_targets",
            "frameworks",
            "video_generation",
            "agentic_construction",
            "memory",
            "acceleration",
            "simulation",
            "reconstruction",
            "note",
        )
    ),
    "conditioning": ("technical_details.conditioning",),
    "training": ("technical_details.training",),
    "code": ("technical_details.code_usage",),
    "world_states": ("technical_details.world_states",),
    "proxies": ("technical_details.proxies",),
    "evaluations": (
        "technical_details.evaluations",
        "technical_details.benchmarks",
        "technical_details.performance_note",
    ),
}

# Covers a module's source facts and the objects explicitly referenced by them.
DEPENDENCY_FIELDS = {
    "bibliography": ("resources",),
    "resources": ("technical_details.models",),
    "datasets": ("resources",),
    "conditioning": (
        "technical_details.models",
        "technical_details.proxies",
        "technical_details.video_generation.configurations",
    ),
    "training": ("technical_details.models", "technical_details.datasets"),
    "code": (
        "components",
        "technical_details.models",
        "technical_details.world_states",
        "technical_details.proxies",
    ),
    "world_states": ("technical_details.models",),
    "proxies": ("technical_details.models", "technical_details.world_states"),
    "evaluations": ("technical_details.models", "technical_details.datasets"),
    "technical_details": ("technical_details.models", "technical_details.world_states"),
}
COVERAGE_STATUSES = ("unrecorded", *get_args(ModuleStatus))


def coverage_counts(papers):
    """Missing coverage stays unrecorded, including on verified papers."""
    result = {module: dict.fromkeys(COVERAGE_STATUSES, 0) for module in MODULE_FIELDS}
    for paper in papers:
        coverage = paper.get("module_coverage", {})
        for module, counts in result.items():
            review = coverage.get(module) if isinstance(coverage, dict) else None
            status = review.get("status") if isinstance(review, dict) else None
            counts[status if isinstance(status, str) and status in counts else "unrecorded"] += 1
    return result


def field_value(record, path, default=None):
    value = record
    for key in path.split("."):
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def referenced_ids(record, module, dependency):
    """Collect local references from this module to a dependency's objects."""
    target = dependency.rsplit(".", 1)[-1]
    names = {
        "resources": {"resource"},
        "models": {
            "model",
            "models",
            "source_model",
            *(["target"] if module in ("conditioning", "proxies") else []),
        },
        "datasets": {"dataset", "datasets"},
        "proxies": {"proxy"},
        "components": {"component"},
        "configurations": {"configuration", "video_configurations"},
        "world_states": {"world_state", "world_states"},
    }[target]

    def collect(value):
        if isinstance(value, dict):
            if "paper" in value and value["paper"] != record.get("id"):
                return
            for key, item in value.items():
                if key in names:
                    if isinstance(item, str):
                        yield item
                    elif isinstance(item, list):
                        yield from (identifier for identifier in item if isinstance(identifier, str))
                yield from collect(item)
        elif isinstance(value, list):
            for item in value:
                yield from collect(item)

    return {
        identifier for field in MODULE_FIELDS[module] for identifier in collect(field_value(record, field))
    }


def changed_module_fields(before, after, module):
    """Identify changes to the reviewed facts or to objects they reference."""
    missing = object()
    changed = [
        field
        for field in MODULE_FIELDS[module]
        if not same_values(field_value(before, field, missing), field_value(after, field, missing))
    ]
    for dependency in DEPENDENCY_FIELDS.get(module, ()):
        ids = referenced_ids(before, module, dependency) | referenced_ids(after, module, dependency)
        if not ids:
            continue
        old = {row["id"]: row for row in field_value(before, dependency, []) if row.get("id") in ids}
        new = {row["id"]: row for row in field_value(after, dependency, []) if row.get("id") in ids}
        if not same_values(old, new):
            changed.append(dependency)
        if dependency == "technical_details.video_generation.configurations" and any(
            not row.get("models") for row in [*old.values(), *new.values()]
        ):
            inherited = "technical_details.video_generation.models"
            if not same_values(
                field_value(before, inherited, missing), field_value(after, inherited, missing)
            ):
                changed.append(inherited)
    return changed


def transition_errors(before, after, *, allow_draft=False):
    """Changes that a contributor cannot grant through the paper YAML."""
    if after is None:
        return ["Paper deletion requires manual review"]
    before = before or {}
    errors = []
    previous = before.get("module_coverage") or {}
    old_details = before.get("technical_details", {})
    new_details = after.get("technical_details", {})
    introduced = sorted(set(REPORTED_FIELDS) & (new_details.keys() - old_details.keys()))
    if introduced:
        errors.append("Use scoped technical modules for new facts: " + ", ".join(introduced))
    for field in sorted(set(REPORTED_FIELDS) & old_details.keys() & new_details.keys()):
        if not same_values(old_details[field], new_details[field]):
            errors.append(f"Preserve {field} or retire it after review. Put new facts in scoped modules.")
    if not allow_draft and before.get("domains") != after.get("domains"):
        classification = (after.get("module_coverage") or {}).get("classification", {})
        if "domains" in after and (
            classification.get("status") not in ("partial", "reviewed")
            or classification.get("status") == "partial"
            and same_values(classification, previous.get("classification"))
        ):
            errors.append("Changed domains require a refreshed classification scope with evidence.")
    for name, module in (after.get("module_coverage") or {}).items():
        if not isinstance(module, dict) or module.get("status") != "reviewed":
            continue
        if (
            same_values(module, previous.get(name))
            and name in MODULE_FIELDS
            and (changed := changed_module_fields(before, after, name))
        ):
            errors.append(
                f"module_coverage.{name}: previous reviewed scope is stale after changes to {', '.join(changed)}; submit partial for fresh confirmation"
            )
    return errors
