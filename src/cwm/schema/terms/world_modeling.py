"""Controlled terms for world modeling."""

from typing import Annotated, Literal

from pydantic import Field

type StateRepresentation = Annotated[
    Literal[
        "explicit_state",
        "program_variables",
        "geometry",
        "physical_parameters",
        "symbolic_state",
        "executable_program",
        "execution_state",
        "neural_state",
        "constraints",
        "unknown",
        "not_reported",
        "not_applicable",
    ],
    Field(json_schema_extra={"vocabulary": "state_representation"}),
]

type Dynamics = Annotated[
    Literal["script", "physics", "learned", "none", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "dynamics"}),
]

type Interaction = Annotated[
    Literal["offline", "editable", "action", "closed_loop", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "interaction"}),
]

type FeedbackSignal = Annotated[
    Literal[
        "execution",
        "visual",
        "physical",
        "trajectory",
        "task",
        "training",
        "unknown",
        "not_reported",
        "not_applicable",
    ],
    Field(json_schema_extra={"vocabulary": "feedback_signal"}),
]

type ReconstructionMethod = Annotated[
    Literal["inverse_graphics", "parameter_fitting", "program_synthesis"],
    Field(json_schema_extra={"vocabulary": "reconstruction_method"}),
]

type StateOwner = Annotated[
    Literal["program", "simulator", "learned_model", "external_environment", "unknown", "not_reported"],
    Field(json_schema_extra={"vocabulary": "state_owner"}),
]

type Stochasticity = Annotated[
    Literal["deterministic", "stochastic", "mixed", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "stochasticity"}),
]

type Observer = Annotated[
    Literal["engine", "policy", "agent", "renderer", "evaluator", "user", "unknown"],
    Field(json_schema_extra={"vocabulary": "observer"}),
]

type ObservationAccess = Annotated[
    Literal["full", "partial", "none", "unknown", "not_reported"],
    Field(json_schema_extra={"vocabulary": "observation_access"}),
]

type Writeback = Annotated[
    Literal["none", "direct", "validated", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "writeback"}),
]

type PersistenceScope = Annotated[
    Literal["observation_view", "active_region", "unknown", "not_reported"],
    Field(json_schema_extra={"vocabulary": "persistence_scope"}),
]

TERMS = {
    "persistence_scope": {
        "values": {
            "observation_view": "Observation view",
            "active_region": "Active processing region",
            "unknown": "Unknown",
            "not_reported": "Not reported",
        },
        "definitions": {
            "observation_view": "Entities outside the named observer's view or visibility boundary.",
            "active_region": "Entities outside the region in which the simulation or state model actively computes updates.",
        },
        "examples": {
            "active_region": [
                "Entities remain stored outside the local update volume and resume evolution when it is revisited."
            ]
        },
    },
    "state_representation": {
        "values": {
            "explicit_state": "Explicit state",
            "program_variables": "Program variables",
            "geometry": "Geometry",
            "physical_parameters": "Physical parameters",
            "symbolic_state": "Symbolic state",
            "executable_program": "Executable program",
            "execution_state": "Software execution state",
            "neural_state": "Neural state",
            "constraints": "Constraints",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "explicit_state": "The authoritative state is directly inspectable or addressable in the documented representation; use when the carrier is not more specifically established.",
            "program_variables": "Explicit runtime variables, records or data structures carry state.",
            "geometry": "Geometry such as meshes, transforms or occupancy is part of the operative state.",
            "physical_parameters": "Operative physical quantities "
            "such as velocity, mass or "
            "material parameters.",
            "symbolic_state": "Inspectable logical facts, predicates "
            "or discrete symbolic state carry "
            "behavior.",
            "executable_program": "Executable program definitions themselves are maintained as state that determines subsequent behavior.",
            "execution_state": "Program or software runtime state maintained during execution.",
            "neural_state": "Model-maintained hidden state or latent "
            "representation determines subsequent "
            "transitions.",
            "constraints": "Explicit constraints maintained as "
            "operative state or its admissible "
            "configuration.",
        },
        "parents": {
            "program_variables": "explicit_state",
            "geometry": "explicit_state",
            "physical_parameters": "explicit_state",
            "symbolic_state": "explicit_state",
            "executable_program": "explicit_state",
            "execution_state": "explicit_state",
            "constraints": "explicit_state",
        },
        "excludes": {
            "executable_program": ["Code that only renders a state or invokes a transition function."],
            "geometry": ["A depth or RGB proxy generated from an unobserved state."],
            "neural_state": ["Renderer latents that only determine appearance."],
        },
    },
    "dynamics": {
        "values": {
            "script": "Explicit rules",
            "physics": "Physics solver",
            "learned": "Neural transition",
            "none": "No state transition",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "script": "Explicit program logic or authored rules advance state.",
            "physics": "Numerical physical integration or solving advances state.",
            "learned": "A trained transition model predicts or advances operative state.",
            "none": "The source establishes that this configuration has no state evolution.",
        },
        "excludes": {
            "learned": ["Learned rendering from simulator-controlled states."],
            "none": ["Absence of a description of transition mechanisms."],
        },
    },
    "interaction": {
        "values": {
            "offline": "Offline synthesis / replay",
            "editable": "Program / parameter editing",
            "action": "Action-conditioned rollout",
            "closed_loop": "Closed-loop environment",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "offline": "Documents offline synthesis or playback without runtime action-driven interaction.",
            "editable": "Users or agents can edit source programs or parameters.",
            "action": "Actions cause modeled state or observation rollouts under a documented contract.",
            "closed_loop": "Observations influence subsequent runtime actions in an interaction loop.",
        },
        "excludes": {
            "closed_loop": [
                "An offline action-conditioned sequence, or offline critique of a generated artifact."
            ]
        },
    },
    "feedback_signal": {
        "values": {
            "execution": "Execution / compilation",
            "visual": "Visual critique",
            "physical": "Physical checks / measurements",
            "trajectory": "Trajectory / parameter fitting",
            "task": "Task success / agent feedback",
            "training": "Model training objective",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "execution": "Execution, compilation or runtime errors inform a subsequent decision.",
            "visual": "Images or other visual observations are assessed and used as feedback.",
            "physical": "Physical measurements or checks contribute a signal.",
            "trajectory": "Trajectories or parameter-fit errors contribute a signal.",
            "task": "Task success, rewards or agent behavior contribute feedback.",
            "training": "An optimization objective informs parameter learning.",
        },
    },
    "reconstruction_method": {
        "values": {
            "inverse_graphics": "Inverse graphics",
            "parameter_fitting": "Parameter fitting",
            "program_synthesis": "Program synthesis",
        },
        "definitions": {
            "inverse_graphics": "Inverts observed visual data to recover scene or rendering parameters.",
            "parameter_fitting": "Fits model parameters to documented observations or measurements.",
            "program_synthesis": "Searches for or generates executable programs explaining observations.",
        },
    },
    "state_owner": {
        "values": {
            "program": "Program",
            "simulator": "Simulator",
            "learned_model": "Learned model",
            "external_environment": "External environment",
            "unknown": "Unknown",
            "not_reported": "Not reported",
        },
        "definitions": {
            "program": "A separate explicit program or state store maintains and commits operative state, including when a learned model predicts candidate updates.",
            "simulator": "An execution or numerical simulation engine outside a learned transition model maintains operative state.",
            "learned_model": "A trained model itself maintains operative state used in subsequent transitions, rather than only predicting updates to a separate authoritative store.",
            "external_environment": "An external physical or software environment maintains operative state.",
        },
        "excludes": {
            "program": ["Code that only invokes a simulator or renders its output."],
            "simulator": ["A simulator used exclusively to create training data."],
            "learned_model": [
                "A renderer that produces observations without maintaining operative state.",
                "A neural predictor whose proposed updates are committed by a separate program-owned state store.",
            ],
        },
        "examples": {
            "program": [
                "PlayGen2: the program commits occupancy and entity updates predicted by learned discovery and transition networks."
            ],
        },
    },
    "stochasticity": {
        "values": {
            "deterministic": "Deterministic",
            "stochastic": "Stochastic",
            "mixed": "Mixed",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "deterministic": "The same current state, action and conditions determine the same next state.",
            "stochastic": "The transition itself samples from or depends on "
            "a random variable under fixed state, action and "
            "conditions.",
            "mixed": "Distinct deterministic and stochastic transition "
            "mechanisms operate in the documented configuration.",
        },
        "excludes": {
            "stochastic": ["Random initialization, randomized policies or appearance noise alone."],
            "mixed": ["A deterministic simulator with randomized initial conditions."],
        },
    },
    "observer": {
        "values": {
            "engine": "Engine",
            "policy": "Policy",
            "agent": "Agent",
            "renderer": "Renderer",
            "evaluator": "Evaluator",
            "user": "User",
            "unknown": "Unknown",
        },
        "definitions": {
            "engine": "Execution or simulation component.",
            "policy": "Decision policy receiving environment information.",
            "agent": "Autonomous system consuming observations, such as a construction agent.",
            "renderer": "Observation generation component.",
            "evaluator": "Experiment or verification component.",
            "user": "Human interacting with the system.",
        },
    },
    "observation_access": {
        "values": {
            "full": "Full state",
            "partial": "Partial state",
            "none": "No state access",
            "unknown": "Unknown",
            "not_reported": "Not reported",
        },
        "definitions": {
            "full": "The named observer has access to the complete "
            "operative state in the specified configuration.",
            "partial": "The named observer receives only a subset or lossy observations of operative state.",
            "none": "The source explicitly establishes that the "
            "observer has no access to operative state or its "
            "observations.",
        },
        "excludes": {
            "full": [
                "A panoramic camera or a high-fidelity image alone.",
                "Privileged task-relevant state that is only a subset of the complete operative state.",
            ],
        },
        "examples": {
            "partial": [
                "A robot policy receives images and proprioception; a success evaluator receives designated object poses. "
                "Record each observer and its inputs separately."
            ],
        },
    },
    "writeback": {
        "values": {
            "none": "No writeback",
            "direct": "Direct writeback",
            "validated": "Validated writeback",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "none": "Generated observations and their rendering latents cannot change subsequent authoritative state during operation.",
            "direct": "Generated observations or their rendering latents update subsequent authoritative state during operation without an explicit acceptance gate.",
            "validated": "Generated observations or their rendering latents update authoritative state only after explicit validation or gating.",
        },
        "examples": {
            "none": [
                "A learned game-state predictor maintains entity records while generated RGB only refreshes renderer history."
            ],
            "direct": [
                "A render-latent correction influences the next predicted geometry state through attention."
            ],
            "validated": [
                "An accepted reconstruction is written into the simulation only after a runtime geometric consistency check."
            ],
        },
        "excludes": {
            "direct": [
                "Storing frames for appearance retrieval.",
                "Offline program debugging or a rendered reward used in later policy training.",
            ],
            "validated": ["A visual quality check that does not modify authoritative state during runtime."],
        },
    },
}
