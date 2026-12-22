"""Module review coverage and the source facts that a review covers."""

from cwm.catalog.format_papers import same_values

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
    "classification": ("summary", "scope", "dimensions", "tasks", "track", "contributions"),
    "resources": ("resources", "resources_checked", "resources_note", "components"),
    "datasets": ("datasets",),
    "models": ("models", "model_overview"),
    "conditioning": ("conditioning",),
    "training": ("training",),
    "code": ("code_usage",),
    "worlds": ("worlds",),
    "proxies": ("proxies",),
    "evaluations": ("evaluations", "benchmarks", "performance_note"),
}

# A human confirmation covers the submitted module and its local dependencies.
# A change to a dependent source group conservatively requires fresh confirmation,
# even for a previously narrower scope. Cross-work facts remain owned and reviewed
# in their respective records; catalog validation checks their stable references.
DEPENDENCY_FIELDS = {
    "bibliography": ("resources",),
    "resources": ("models",),
    "datasets": ("resources",),
    "conditioning": ("models", "proxies"),
    "training": ("model_overview", "models", "datasets"),
    "code": ("components", "models", "worlds"),
    "worlds": ("models",),
    "proxies": ("models",),
    "evaluations": ("datasets",),
}
COVERAGE_STATUSES = ("unrecorded", "not_checked", "partial", "reviewed", "not_applicable")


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


def changed_module_fields(before, after, module):
    """Identify potentially stale module review scope after a source change."""
    fields = (*MODULE_FIELDS[module], *DEPENDENCY_FIELDS.get(module, ()))
    return [
        field
        for field in fields
        if (field in before) != (field in after) or not same_values(before.get(field), after.get(field))
    ]
