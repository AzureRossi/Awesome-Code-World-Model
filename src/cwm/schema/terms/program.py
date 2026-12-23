"""Controlled terms for program."""

from typing import Annotated, Literal

from pydantic import Field

type CodeStage = Annotated[
    Literal[
        "construction",
        "training",
        "inference",
        "interaction",
        "evaluation",
        "unknown",
        "not_reported",
        "not_applicable",
    ],
    Field(json_schema_extra={"vocabulary": "code_stage"}),
]

type CodeRole = Annotated[
    Literal[
        "scene",
        "transition",
        "solver",
        "proxy",
        "hypothesis",
        "verifier",
        "environment",
        "target",
        "unknown",
        "not_reported",
        "not_applicable",
    ],
    Field(json_schema_extra={"vocabulary": "code_role"}),
]

type CodeOrigin = Annotated[
    Literal["authored", "generated", "existing", "edited", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "code_origin"}),
]

type AgentStrategy = Annotated[
    Literal["single_agent", "multi_agent"], Field(json_schema_extra={"vocabulary": "agent_strategy"})
]

TERMS = {
    "code_stage": {
        "values": {
            "construction": "Construction",
            "training": "Training",
            "inference": "Inference",
            "interaction": "Interaction",
            "evaluation": "Evaluation",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "construction": "Code is used to author or recover a world, program, asset or specification.",
            "training": "Code participates in data preparation, supervision or the model-learning procedure documented by the work.",
            "inference": "Code executes as part of the generation, prediction or reasoning path.",
            "interaction": "Code executes during an action-driven or editable runtime environment.",
            "evaluation": "Code executes to measure, verify or compare a documented experimental outcome.",
        },
        "excludes": {
            "interaction": ["Offline construction of a static proxy subsequently used during a rollout."],
            "inference": ["Code used exclusively to create precomputed training examples."],
        },
    },
    "code_role": {
        "values": {
            "scene": "Scene / asset construction",
            "transition": "State-transition rules",
            "solver": "Physical solver / simulation",
            "proxy": "Visual / temporal proxy",
            "hypothesis": "Executable hypothesis",
            "verifier": "Verifier / evaluator",
            "environment": "Learning environment",
            "target": "Execution prediction target",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "scene": "Constructs scenes, assets, geometry or their editable descriptions.",
            "transition": "Implements state updates or explicit transition rules.",
            "solver": "Implements or drives numerical simulation as a documented role.",
            "proxy": "Produces intermediate controllable visual or temporal signals.",
            "hypothesis": "Represents a candidate executable explanation of observations.",
            "verifier": "Checks an artifact, model or behavior using executable tests.",
            "environment": "Implements state and actions for a learning or interacting agent.",
            "target": "Execution of a program is itself the prediction target.",
        },
        "excludes": {
            "transition": ["Code that only invokes a renderer."],
            "proxy": ["A proxy itself, without an identified executable production role."],
            "solver": ["A library name without a verified simulation role."],
        },
    },
    "code_origin": {
        "values": {
            "authored": "Authored",
            "generated": "Generated",
            "existing": "Existing",
            "edited": "Edited",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "authored": "Created through manual or expert programming for the documented method.",
            "generated": "Synthesized by an automated system for the documented use.",
            "existing": "Uses an existing program or code artifact.",
            "edited": "Modifies an existing program or artifact.",
        },
    },
    "agent_strategy": {
        "values": {"single_agent": "Single agent", "multi_agent": "Multi-agent"},
        "definitions": {
            "single_agent": "One agent performs the documented construction workflow.",
            "multi_agent": "Multiple agents have distinct coordinated "
            "roles within the construction workflow.",
        },
    },
}
