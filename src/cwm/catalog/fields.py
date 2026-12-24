"""Searchable source paths and derived fields for the paper index."""

from collections import defaultdict
from copy import deepcopy
from functools import cache

from cwm.catalog.schema import paper_schema
from cwm.schema.details import REPORTED_FIELDS, TECHNICAL_GROUPS

DERIVED = {
    "reported_code_roles": ("Code roles", "list", "work_code_role"),
    "track.any": ("Any track", "list", "track"),
    "evaluated_benchmarks": ("Evaluated benchmarks", "list", "name"),
    "baselines": ("Baselines", "list", "name"),
    "training_datasets": ("Training datasets", "list", "name"),
    "base_models": ("Base models", "list", "name"),
    "delivery": ("Delivery", "list", "delivery"),
    "github.stars": ("GitHub stars", "number", None),
    "huggingface.upvotes": ("Hugging Face upvotes", "number", None),
    "code.released": ("Code released", "boolean", None),
    "weights.released": ("Weights released", "boolean", None),
    "code.linked": ("Code link indexed", "boolean", None),
    "data.linked": ("Data link indexed", "boolean", None),
    "weights.linked": ("Weights link indexed", "boolean", None),
    "public_data": ("Public dataset", "boolean", None),
    "resource_status.status": ("Resource index status", "string", None),
    "components.download_access": ("Verified component download access", "string", "release_access"),
    "technical_details.datasets.releases.download_access": (
        "Verified dataset download access",
        "string",
        "release_access",
    ),
    "taxonomy_nodes": ("Taxonomy (includes descendants)", "list", None),
    "direct_nodes": ("Direct taxonomy", "list", None),
    "objects": ("Exact object IDs", "list", None),
    "cross_direction": ("Cross-direction objects", "list", None),
    "identifier_keys": ("Publication identifiers", "list", None),
    "year": ("Publication year", "number", None),
    "month": ("Publication month", "string", None),
    "technical_details.evaluations.baselines": ("Baselines in this evaluation", "list", "name"),
    "technical_details.evaluations.baseline_keys": (
        "Comparison identifiers in this evaluation",
        "list",
        None,
    ),
    "technical_details.training.stages.dataset_names": ("Datasets used in this stage", "list", "name"),
    "technical_details.training.stages.data_accesses": (
        "Data access in this stage",
        "list",
        "dataset_access",
    ),
    "technical_details.evaluations.comparisons.target_keys": ("Comparison identifiers", "list", None),
    "technical_details.training.stages.data.access": (
        "Actual training data access",
        "string",
        "dataset_access",
    ),
    "technical_details.training.stages.data.name": ("Actual training data name", "string", "name"),
    "technical_details.training.stages.access": ("Stage data access", "string", None),
    "technical_details.training.multi_stage": ("Multi-stage training", "boolean", None),
    "search_text": ("Full text", "string", None),
    "author_text": ("Original author wording", "string", None),
}


FIELD_GROUPS = {
    "Identity & Publications": {
        "id",
        "title",
        "short_title",
        "authors",
        "institutions",
        "published",
        "date_basis",
        "publications",
        "identifiers",
        "identifier_keys",
        "relations",
        "year",
        "month",
    },
    "Overview": {"tldr", "abstract", "contributions", "search_text", "author_text"},
    "Classification": {
        "track",
        "tasks",
        "domains",
        "taxonomy",
        "taxonomy_nodes",
        "direct_nodes",
        "objects",
        "cross_direction",
    },
    "Resources": {
        "resources",
        "components",
        "resource_status",
        "code",
        "data",
        "weights",
        "public_data",
        "github",
        "huggingface",
        "resources_checked",
        "resources_note",
    },
    "Verification": {"verification", "module_coverage", "author_statements", "added"},
    "Model Architecture": ("base_models",),
    "Rendering & Conditioning": ("delivery",),
    "Training & Data": (
        "training_data_uses",
        "dataset_scales",
        "dataset_releases",
        "training_datasets",
        "training_model_updates",
    ),
    "World Modeling": ("world_observability", "world_persistence", "world_feedback"),
    "Evaluation": ("evaluation_comparisons", "evaluated_benchmarks", "baselines"),
    "Program & Agent": ("reported_code_roles",),
}
ROOT_GROUP = {root: group for group, roots in FIELD_GROUPS.items() for root in roots}
TECHNICAL_GROUP = {
    **{module: group for group, modules in TECHNICAL_GROUPS.items() for module in modules},
    "world_representation": "World Modeling",
    "interaction": "World Modeling",
    "code_roles": "Program & Agent",
    "refinement_signals": "Program & Agent",
    "evaluation_targets": "Evaluation",
}


def group(path):
    root, _, rest = path.partition(".")
    if root == "technical_details":
        return TECHNICAL_GROUP.get(rest.partition(".")[0], "Technical Details")
    return ROOT_GROUP.get(root, "Technical Details")


def source_fields():
    return deepcopy(_source_fields())


METADATA = (
    "description",
    "reference_name",
    "vocabulary",
    "unit",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minLength",
    "maxLength",
    "format",
)


@cache
def _source_fields():
    schema = paper_schema()
    definitions = schema["$defs"]
    result = {}

    def resolve(node):
        if "$ref" in node:
            target = node["$ref"].rsplit("/", 1)[-1]
            return {**resolve(definitions[target]), **node, "model": target}
        if "anyOf" in node:
            choices = [resolve(item) for item in node["anyOf"] if item.get("type") != "null"]
            if len(choices) == 1:
                return {**choices[0], **node, "nullable": True}
            kinds = {choice.get("type") for choice in choices}
            if kinds <= {"number", "integer"}:
                return {**choices[0], **node, "type": "number"}
            # Evidence can be a single source or a list. Expose presence only.
            return {**node, "type": "string" if "string" in kinds else "object"}
        if "oneOf" in node:
            # Project a tagged union once, merging its discriminator choices.
            tag = node["discriminator"]["propertyName"]
            props = {}
            options = []
            for choice in node["oneOf"]:
                props.update(resolve(choice)["properties"])
                item = props[tag]
                options.extend(item["enum"] if "enum" in item else [item["const"]])
            props[tag] = {**props[tag], "enum": options}
            return {**node, "type": "object", "properties": props}
        return node

    def walk(properties, prefix="", collections=()):
        for name, raw in properties.items():
            path = prefix + name
            node = resolve(raw)
            many = node["type"] == "array"
            item = resolve(node["items"]) if many else node
            field = {"path": path, "type": "list" if many else node["type"], "collections": list(collections)}
            for key in METADATA:
                if key in node:
                    field[key] = node[key]
            if many:
                field["item_type"] = item["type"]
                if item["type"] == "object":
                    field["item_model"] = item["model"]
                if "vocabulary" in item:
                    field["vocabulary"] = item["vocabulary"]
            elif node.get("nullable"):
                field["nullable"] = True
            if "enum" in item:
                field["options"] = item["enum"]
            elif "const" in item:
                field["options"] = [item["const"]]
            result[path] = field
            if "properties" in item:
                walk(item["properties"], path + ".", (*collections, path) if many else collections)

    walk(schema["properties"])
    return result


@cache
def vocabulary_paths():
    return frozenset(path for path, field in _source_fields().items() if "vocabulary" in field)


def field_catalog():
    return deepcopy(_field_catalog())


@cache
def _field_catalog():
    fields = {
        path: {**field, "label": path.split(".")[-1].replace("_", " ").capitalize()}
        for path, field in source_fields().items()
    }
    # Derived properties inherit the same list boundaries as ordinary source fields.
    collections = {key for key, field in fields.items() if field["type"] == "list"}
    for path, (label, kind, vocabulary) in DERIVED.items():
        parts = path.split(".")
        parents = (".".join(parts[:i]) for i in range(1, len(parts)))
        field = {
            "path": path,
            "label": label,
            "type": kind,
            "collections": [parent for parent in parents if parent in collections],
            "derived": True,
        }
        if kind == "list":
            field["item_type"] = "string"
        if vocabulary == "name":
            field["reference_name"] = True
        elif vocabulary:
            field["vocabulary"] = vocabulary
        if path in ("code.released", "weights.released"):
            field["nullable"] = True
        fields[path] = field
    children = defaultdict(list)
    for path, field in fields.items():
        if parents := field["collections"]:
            children[parents[-1]].append(path)
    # Flatten the common nested object sets for single-binding queries. Reuse
    # the source field metadata for both the row and its surrounding context.
    dataset = "technical_details.datasets"
    stage = "technical_details.training.stages"
    evaluation = "technical_details.evaluations"
    world = "technical_details.world_states"
    dataset_context = {
        "dataset": (dataset + ".id", "Dataset ID"),
        "dataset_name": (dataset + ".name", "Dataset name"),
    }
    for collection, source, label, context in (
        (
            "world_observability",
            world + ".observability",
            "World state observability",
            {
                "world_state": (world + ".id", "World state ID"),
                "world_scope": (world + ".scope", "World state scope"),
            },
        ),
        (
            "world_persistence",
            world + ".persistence",
            "Scoped world persistence",
            {
                "world_state": (world + ".id", "World state ID"),
                "world_scope": (world + ".scope", "World state scope"),
            },
        ),
        (
            "world_feedback",
            world + ".feedback",
            "World state feedback",
            {"world_state": (world + ".id", "World state ID")},
        ),
        (
            "training_model_updates",
            stage + ".parameter_updates_by_model",
            "Training parameter updates",
            {"stage": (stage + ".id", "Training stage ID"), "kind": (stage + ".kind", "Training stage kind")},
        ),
        (
            "dataset_releases",
            dataset + ".releases",
            "Dataset releases",
            {**dataset_context, "dataset_access": (dataset + ".access", "Dataset access")},
        ),
        (
            "dataset_scales",
            dataset + ".scale",
            "Dataset scale measures",
            {**dataset_context, "subset": (dataset + ".releases.subset", "Release subset")},
        ),
        (
            "training_data_uses",
            stage + ".data",
            "Training data uses",
            {
                "stage": (stage + ".id", "Training stage ID"),
                "models": (stage + ".models", "Model IDs"),
                "methods": (stage + ".methods", "Training methods"),
                "version": (dataset + ".version", "Dataset version"),
            },
        ),
        (
            "evaluation_comparisons",
            evaluation + ".comparisons",
            "Evaluation comparison rows",
            {
                key: (evaluation + "." + key, title)
                for key, title in (
                    ("suite", "Evaluation suite"),
                    ("version", "Evaluation version"),
                    ("task", "Evaluation task"),
                    ("split", "Evaluation split"),
                    ("role", "Evaluation role"),
                )
            },
        ),
    ):
        fields[collection] = {
            **fields[source],
            "path": collection,
            "source_path": source,
            "label": label,
            "collections": [],
            "derived": True,
        }
        for path in children[source]:
            field = fields[path]
            target = collection + path[len(source) :]
            fields[target] = {
                **field,
                "path": target,
                "source_path": path,
                "collections": [collection],
                "derived": True,
            }
        for key, (reference, title) in context.items():
            path = collection + "." + key
            fields[path] = {
                **fields[reference],
                "path": path,
                "label": title,
                "collections": [collection],
                "derived": True,
            }
    for path, field in fields.items():
        kind = field["type"]
        field["queryable"] = len(field["collections"]) <= 1
        field["group"] = group(field["path"])
        if path.startswith("technical_details.") and path.split(".")[1] in REPORTED_FIELDS:
            field["reported"] = True
        ops = ["exists", "missing"]
        if kind == "list":
            ops.extend(["any"] if field.get("item_type") == "object" else ["in", "not in"])
        elif kind != "object":
            ops.extend(["==", "!=", "in", "not in"])
            if kind in ("number", "integer", "string") and field.keys().isdisjoint(
                ("vocabulary", "options", "reference_name")
            ):
                ops.extend(["<", "<=", ">", ">="])
        field["operations"] = ops
    return fields
