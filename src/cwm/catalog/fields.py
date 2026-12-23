"""Searchable source paths and derived fields shared by the index and local CLI."""

from functools import cache

from cwm.catalog.schema import load_schema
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


def group(path):
    root = path.split(".")[0]
    if root in {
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
    }:
        return "Identity & Publications"
    if root in {"tldr", "abstract", "contributions", "search_text", "author_text"}:
        return "Overview"
    if root in {
        "track",
        "tasks",
        "domains",
        "taxonomy",
        "taxonomy_nodes",
        "direct_nodes",
        "objects",
        "cross_direction",
    }:
        return "Classification"
    if root in {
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
    }:
        return "Resources"
    if root in {"verification", "module_coverage", "author_statements", "added"}:
        return "Verification"
    parts = path.split(".")
    if root == "technical_details" and len(parts) > 1:
        module = parts[1]
        if module in REPORTED_FIELDS:
            return {
                "world_representation": "World Modeling",
                "interaction": "World Modeling",
                "code_roles": "Program & Agent",
                "refinement_signals": "Program & Agent",
                "evaluation_targets": "Evaluation",
            }[module]
        for name, modules in TECHNICAL_GROUPS.items():
            if module in modules:
                return name
    for name, paths in {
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
    }.items():
        if root in paths:
            return name
    return "Technical Details"


@cache
def source_fields():
    schema = load_schema()
    definitions = schema.get("$defs", {})
    fields = {}

    def expand(node):
        if "$ref" in node:
            return {**expand(definitions[node["$ref"].rsplit("/", 1)[-1]]), **node}
        alternatives = node.get("anyOf") or node.get("oneOf")
        if alternatives:
            choices = [expand(item) for item in alternatives if item.get("type") != "null"]
            if not choices:
                return node
            if len(choices) == 1:
                return {**choices[0], **node}
            kinds = {choice.get("type") for choice in choices}
            if kinds <= {"integer", "number"} or len(kinds) == 1 and kinds <= {"string", "boolean"}:
                common = {
                    key: value
                    for key, value in choices[0].items()
                    if all(choice.get(key) == value for choice in choices[1:])
                }
                if all("enum" in choice or "const" in choice for choice in choices):
                    common["enum"] = list(
                        dict.fromkeys(
                            value for choice in choices for value in choice.get("enum", [choice.get("const")])
                        )
                    )
                return {
                    **common,
                    **node,
                    "type": "number" if len(kinds) > 1 else next(iter(kinds)),
                }
            if kinds == {"object"}:
                properties = {}
                for choice in choices:
                    for key, value in choice.get("properties", {}).items():
                        if key not in properties:
                            properties[key] = value
                        elif properties[key] != value:
                            properties[key] = {"anyOf": [properties[key], value]}
                return {**node, "type": "object", "properties": properties}
            # Topic membership also accepts a bare node ID.
            if any(choice.get("type") == "string" for choice in choices):
                return {"type": "string"}
        return node

    def walk(node, path="", collections=()):
        node = expand(node)
        kind = node.get("type", "object")
        if path:
            field = {
                "path": path,
                "type": kind,
                "collections": list(collections),
            }
            for key in (
                "reference_name",
                "vocabulary",
                "description",
                "unit",
                "minimum",
                "maximum",
                "exclusiveMinimum",
                "exclusiveMaximum",
                "minLength",
                "maxLength",
            ):
                if key in node:
                    field[key] = node[key]
            if "enum" in node or "const" in node:
                field["options"] = node.get("enum", [node.get("const")])
            if node.get("format"):
                field["format"] = node["format"]
            if any(choice.get("type") == "null" for choice in node.get("anyOf", [])):
                field["nullable"] = True
            fields[path] = field
        if kind == "array":
            item = expand(node.get("items", {}))
            fields[path]["type"] = "list"
            fields[path]["item_type"] = item.get("type", "object")
            if "vocabulary" in item:
                fields[path]["vocabulary"] = item["vocabulary"]
            if "enum" in item or "const" in item:
                fields[path]["options"] = item.get("enum", [item.get("const")])
            if "$ref" in item and item.get("type") == "object":
                fields[path]["item_model"] = item["$ref"].rsplit("/", 1)[-1]
            if item.get("type") == "object":
                for key, child in item.get("properties", {}).items():
                    walk(child, path + "." + key, (*collections, path))
        elif kind == "object":
            for key, child in node.get("properties", {}).items():
                walk(child, path + "." + key if path else key, collections)

    walk(schema)
    return fields


@cache
def field_catalog():
    fields = {
        path: {**field, "label": path.split(".")[-1].replace("_", " ").capitalize(), "group": group(path)}
        for path, field in source_fields().items()
    }
    for path, (label, kind, vocabulary) in DERIVED.items():
        field = {
            "path": path,
            "label": label,
            "type": kind,
            "group": group(path),
            "collections": [],
            "derived": True,
        }
        if path.startswith("technical_details.training.stages."):
            field["collections"] = ["technical_details.training.stages"]
            if path.startswith("technical_details.training.stages.data."):
                field["collections"].append("technical_details.training.stages.data")
        if path.startswith("technical_details.evaluations."):
            field["collections"] = ["technical_details.evaluations"]
        if path.startswith("technical_details.evaluations.comparisons."):
            field["collections"] = [
                "technical_details.evaluations",
                "technical_details.evaluations.comparisons",
            ]
        if path.startswith("components."):
            field["collections"] = ["components"]
        if path.startswith("technical_details.datasets.releases."):
            field["collections"] = ["technical_details.datasets", "technical_details.datasets.releases"]
        if kind == "list":
            field["item_type"] = "string"
        if vocabulary == "name":
            field["reference_name"] = True
        elif vocabulary:
            field["vocabulary"] = vocabulary
        if path in ("code.released", "weights.released"):
            field["nullable"] = True
        fields[path] = field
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
        for path, field in list(fields.items()):
            if not path.startswith(source + ".") or field["collections"] != fields[source]["collections"] + [
                source
            ]:
                continue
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
        field["operations"] = ["exists", "missing"] + (
            (["any"] if field.get("item_type") == "object" else ["in", "not in"])
            if kind == "list"
            else []
            if kind == "object"
            else [
                "==",
                "!=",
                "in",
                "not in",
                *(
                    ["<", "<=", ">", ">="]
                    if kind in ("number", "integer", "string")
                    and not any(key in field for key in ("vocabulary", "options", "reference_name"))
                    else []
                ),
            ]
        )
    return fields
