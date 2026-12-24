"""Controlled terms for evaluation."""

from typing import Annotated, Literal

from pydantic import Field

type EvaluationRole = Annotated[
    Literal["proposed", "used"], Field(json_schema_extra={"vocabulary": "evaluation_role"})
]

type ComparisonSource = Annotated[
    Literal["quoted", "rerun", "unknown"], Field(json_schema_extra={"vocabulary": "comparison_source"})
]

type EvaluationStage = Annotated[
    Literal["construction", "state_transition", "rendering", "system", "downstream"],
    Field(json_schema_extra={"vocabulary": "evaluation_stage"}),
]

type Generalization = Annotated[
    Literal[
        "new_tasks",
        "new_scenes",
        "new_rules",
        "new_entities",
        "counterfactual_actions",
        "long_horizon",
        "cross_proxy",
    ],
    Field(json_schema_extra={"vocabulary": "generalization"}),
]

TERMS = {
    "evaluation_role": {
        "values": {"proposed": "Proposed protocol", "used": "Used in experiments"},
        "definitions": {
            "proposed": "Defines or proposes a protocol or evaluation setup.",
            "used": "The source documents an experiment actually conducted with this protocol or setting.",
        },
        "excludes": {"used": ["A mention of a benchmark, a proposed test, or an unrelated citation."]},
    },
    "comparison_source": {
        "values": {"quoted": "Quoted results", "rerun": "Re-run results", "unknown": "Unknown"},
        "definitions": {
            "quoted": "Uses result values cited from other work.",
            "rerun": "Re-executes a comparison system under the documented experimental conditions.",
        },
    },
    "evaluation_stage": {
        "values": {
            "construction": "Program or world construction",
            "state_transition": "State transition",
            "rendering": "Observation rendering",
            "system": "End-to-end system",
            "downstream": "Downstream task",
        },
        "definitions": {
            "construction": "Tests creation or recovery of programs, "
            "assets, parameters or initial environments.",
            "state_transition": "Tests operative state evolution, including behavior under actions.",
            "rendering": "Tests realized observations under specified conditions.",
            "system": "Tests the integrated system with component interactions.",
            "downstream": "Tests performance on a separate application using the system or artifacts.",
        },
    },
    "generalization": {
        "values": {
            "new_tasks": "New tasks",
            "new_scenes": "New scenes",
            "new_rules": "New rules",
            "new_entities": "New entities",
            "counterfactual_actions": "Counterfactual actions",
            "long_horizon": "Long-horizon trajectories",
            "cross_proxy": "Cross-proxy robustness",
        },
        "definitions": {
            "new_tasks": "Evaluation on tasks withheld from the relevant training or construction context.",
            "new_scenes": "Evaluation on held-out scene configurations.",
            "new_rules": "Evaluation on unseen rules or transition laws.",
            "new_entities": "Evaluation with entities held out of the "
            "relevant training or construction context.",
            "counterfactual_actions": "Evaluates outcomes under altered actions or interventions.",
            "long_horizon": "Tests trajectories beyond the documented short context or horizon.",
            "cross_proxy": "Tests transfer or robustness across distinct proxy sources or perturbations.",
        },
    },
}
