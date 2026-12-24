"""Work-level descriptors retained until the underlying papers are re-read."""

from typing import Annotated, Literal

from pydantic import Field

type WorkCodeRole = Annotated[
    Literal[
        "scene", "transition", "solver", "proxy", "hypothesis", "verifier", "environment", "target", "none"
    ],
    Field(json_schema_extra={"vocabulary": "work_code_role"}),
]

type WorkRepresentation = Annotated[
    Literal[
        "scene_program",
        "state_program",
        "physics_program",
        "proxy_video",
        "program_model",
        "execution_trace",
        "language",
        "constraints",
        "neural_material",
        "video_latents",
    ],
    Field(json_schema_extra={"vocabulary": "work_representation"}),
]

type WorkDynamics = Annotated[
    Literal["script", "physics", "hybrid", "learned", "none", "unknown"],
    Field(json_schema_extra={"vocabulary": "work_dynamics"}),
]

type WorkFeedback = Annotated[
    Literal["execution", "visual", "physical", "trajectory", "task", "training", "none"],
    Field(json_schema_extra={"vocabulary": "work_feedback"}),
]

type WorkInteraction = Annotated[
    Literal["offline", "editable", "action", "closed_loop", "none", "unknown"],
    Field(json_schema_extra={"vocabulary": "work_interaction"}),
]

type WorkEvaluation = Annotated[
    Literal["execution", "visual", "physical", "functional", "latency", "reasoning"],
    Field(json_schema_extra={"vocabulary": "work_evaluation"}),
]

TERMS = {
    "work_code_role": {
        "values": {
            "scene": "Scene / asset construction",
            "transition": "State-transition rules",
            "solver": "Physical solver / simulation",
            "proxy": "Visual / temporal proxy",
            "hypothesis": "Executable hypothesis",
            "verifier": "Verifier / evaluator",
            "environment": "Learning environment",
            "target": "Execution prediction target",
            "none": "No executable world code",
        }
    },
    "work_representation": {
        "values": {
            "scene_program": "Scene program",
            "state_program": "Explicit state + rules",
            "physics_program": "Physical program + parameters",
            "proxy_video": "Proxy video / geometry conditions",
            "program_model": "Transition / world program",
            "execution_trace": "Software execution trace",
            "language": "Physical language",
            "constraints": "Scene constraints",
            "neural_material": "Material parameters + neural geometry",
            "video_latents": "Video latents / decoder cache",
        }
    },
    "work_dynamics": {
        "values": {
            "script": "Authored / synthesized rules",
            "physics": "Numerical physics engine",
            "hybrid": "Rules + physics / rendering",
            "learned": "Learned neural transition",
            "none": "No dynamics model",
            "unknown": "Not established",
        }
    },
    "work_feedback": {
        "values": {
            "execution": "Execution / compilation",
            "visual": "Visual critique",
            "physical": "Physical checks / measurements",
            "trajectory": "Trajectory / parameter fitting",
            "task": "Task success / agent feedback",
            "training": "Model training objective",
            "none": "Not specified",
        }
    },
    "work_interaction": {
        "values": {
            "offline": "Offline synthesis / replay",
            "editable": "Program / parameter editing",
            "action": "Action-conditioned rollout",
            "closed_loop": "Closed-loop environment",
            "none": "Not applicable",
            "unknown": "Not established",
        }
    },
    "work_evaluation": {
        "values": {
            "execution": "Executability",
            "visual": "Visual / geometric fidelity",
            "physical": "Physical fidelity",
            "functional": "Functional / task success",
            "latency": "Latency / throughput",
            "reasoning": "Reasoning / prediction quality",
        }
    },
}
