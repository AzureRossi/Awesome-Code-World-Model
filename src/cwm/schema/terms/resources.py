"""Controlled terms for resources."""

from typing import Annotated, Literal

from pydantic import Field

type ReleaseAccess = Annotated[
    Literal["public", "gated", "restricted", "unknown"],
    Field(json_schema_extra={"vocabulary": "release_access"}),
]

type ReleaseCoverage = Annotated[
    Literal["full", "partial", "unknown"], Field(json_schema_extra={"vocabulary": "release_coverage"})
]

type ReleasePlan = Annotated[
    Literal["announced", "explicitly_not_planned", "undisclosed", "unknown"],
    Field(json_schema_extra={"vocabulary": "release_plan"}),
]

type ResourceRole = Annotated[
    Literal["official", "third_party", "upstream", "unknown", "not_reported"],
    Field(json_schema_extra={"vocabulary": "resource_role"}),
]

type Reachability = Annotated[
    Literal["reachable", "unreachable", "unknown"], Field(json_schema_extra={"vocabulary": "reachability"})
]

type ComponentKind = Annotated[
    Literal[
        "training",
        "pretraining",
        "finetuning",
        "inference",
        "evaluation",
        "data_processing",
        "preprocessing",
        "configuration",
        "environment",
        "weights",
        "assets",
    ],
    Field(json_schema_extra={"vocabulary": "component_kind"}),
]

TERMS = {
    "release_access": {
        "values": {"public": "Public", "gated": "Gated", "restricted": "Restricted", "unknown": "Unknown"},
        "definitions": {
            "public": "The exact released material can be obtained without gated access.",
            "gated": "Released material requires a request, account approval or equivalent gate.",
            "restricted": "Released material is available only under specific documented access conditions.",
        },
        "excludes": {
            "public": [
                "An accessible resource page or a permissive license alone.",
                "A different edition or subset that is downloadable.",
            ],
        },
    },
    "release_coverage": {
        "values": {"full": "Full", "partial": "Partial", "unknown": "Unknown"},
        "definitions": {
            "full": "The source establishes release of all material at the recorded scope, which may differ from all inputs used by the work.",
            "partial": "Only a stated part of the material at the recorded scope has been released.",
        },
        "excludes": {"full": ["A link to a repository that includes only inference code."]},
    },
    "release_plan": {
        "values": {
            "announced": "Announced",
            "explicitly_not_planned": "Explicitly not planned",
            "undisclosed": "Undisclosed",
            "unknown": "Unknown",
        },
        "definitions": {
            "announced": "The responsible authors or maintainers explicitly announce a future release.",
            "explicitly_not_planned": "The responsible authors or "
            "maintainers explicitly state they do "
            "not plan a release.",
            "undisclosed": "Checked relevant sources do not state a release plan.",
        },
        "excludes": {"explicitly_not_planned": ["A missing code link or an unanswered release request."]},
    },
    "resource_role": {
        "values": {
            "official": "Official",
            "third_party": "Third party",
            "upstream": "Upstream dependency",
            "unknown": "Unknown",
            "not_reported": "Not reported",
        },
        "definitions": {
            "official": "A resource linked or attributed as official by the "
            "authors or responsible organization.",
            "third_party": "A resource provided by an independent party.",
            "upstream": "An underlying dependency or external component used by the work.",
        },
    },
    "reachability": {
        "values": {"reachable": "Reachable", "unreachable": "Unreachable", "unknown": "Unknown"}
    },
    "component_kind": {
        "values": {
            "training": "Training code",
            "pretraining": "Pretraining code",
            "finetuning": "Fine-tuning code",
            "inference": "Inference code",
            "evaluation": "Evaluation code",
            "data_processing": "Data processing",
            "preprocessing": "Preprocessing code",
            "configuration": "Configuration",
            "environment": "Environment",
            "weights": "Model weights",
            "assets": "Assets",
        },
        "definitions": {
            "training": "Training code spanning multiple stages or with no documented stage. Prefer a specific stage when known.",
            "pretraining": "Code for the initial training of a base model.",
            "finetuning": "Code that adapts an existing checkpoint to a task or dataset.",
            "data_processing": "Dataset collection, synthesis, selection or transformation across a pipeline.",
            "preprocessing": "Code preparing existing examples for model input, such as tokenization or normalization.",
        },
    },
}
