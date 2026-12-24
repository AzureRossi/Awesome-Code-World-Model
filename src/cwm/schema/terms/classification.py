"""Controlled terms for classification."""

from typing import Annotated, Literal

from pydantic import Field

type TrackKind = Annotated[
    Literal["method", "benchmark", "dataset", "system", "analysis", "survey"],
    Field(json_schema_extra={"vocabulary": "track"}),
]

type Task = Annotated[
    Literal[
        "world_construction",
        "scene_construction",
        "simulation_authoring",
        "state_execution",
        "observation_rendering",
        "visual_reconstruction",
        "system_identification",
        "rule_induction",
        "execution_prediction",
        "software_reconstruction",
        "planning",
        "supervision",
        "experience_generation",
        "environment_construction",
        "verification",
        "controlled_rendering",
        "physical_parameter_identification",
        "executable_verification",
    ],
    Field(json_schema_extra={"vocabulary": "task"}),
]

type WorkDomain = Annotated[
    Literal["general", "physical", "embodied", "games", "video", "software"],
    Field(json_schema_extra={"vocabulary": "work_domain"}),
]

TASK_GROUPS = [
    {
        "id": "construct",
        "name": "Construct",
        "tasks": [
            "world_construction",
            "scene_construction",
            "simulation_authoring",
            "environment_construction",
        ],
    },
    {
        "id": "run_observe",
        "name": "Run and observe",
        "tasks": ["state_execution", "observation_rendering", "controlled_rendering"],
    },
    {
        "id": "infer_reconstruct",
        "name": "Infer and reconstruct",
        "tasks": [
            "visual_reconstruction",
            "system_identification",
            "rule_induction",
            "execution_prediction",
            "software_reconstruction",
            "physical_parameter_identification",
        ],
    },
    {"id": "utilize", "name": "Utilize", "tasks": ["planning", "supervision", "experience_generation"]},
    {
        "id": "verify_evaluate",
        "name": "Verify and evaluate",
        "tasks": ["verification", "executable_verification"],
    },
]

TERMS = {
    "track": {
        "values": {
            "method": "Method",
            "benchmark": "Benchmark",
            "dataset": "Dataset",
            "system": "System",
            "analysis": "Analysis",
            "survey": "Survey",
        },
        "definitions": {
            "method": "Introduces a research procedure, algorithm or model as the main or additional output.",
            "benchmark": "Introduces a protocol with tasks, submitted artifacts and success criteria.",
            "dataset": "Introduces a defined data collection or subset as a research contribution.",
            "system": "Introduces an integrated implementation or operational platform as a research output.",
            "analysis": "Provides theoretical, empirical or diagnostic findings about a research question.",
            "survey": "Synthesizes relevant existing work using an explicitly described review scope.",
        },
        "excludes": {
            "dataset": ["Using an existing dataset without introducing one."],
            "benchmark": ["Reporting a metric on an existing protocol."],
        },
    },
    "task": {
        "values": {
            "world_construction": "World construction",
            "scene_construction": "Scene / asset construction",
            "simulation_authoring": "Simulation authoring",
            "state_execution": "State execution",
            "observation_rendering": "Observation rendering",
            "visual_reconstruction": "Visual reconstruction",
            "system_identification": "System identification",
            "rule_induction": "Rule induction",
            "execution_prediction": "Execution prediction",
            "software_reconstruction": "Software-environment reconstruction",
            "planning": "Planning",
            "supervision": "Supervision",
            "experience_generation": "Experience generation",
            "environment_construction": "Learning environment construction",
            "verification": "Verification",
            "controlled_rendering": "Controllable rendering",
            "physical_parameter_identification": "Physical parameter identification",
            "executable_verification": "Executable verification",
        },
        "definitions": {
            "world_construction": "Constructs a world configuration with executable "
            "state or behavior from specifications.",
            "scene_construction": "Builds editable scene, geometry or asset programs.",
            "simulation_authoring": "Authors code or configuration that executes a simulation.",
            "state_execution": "Runs or advances operative world state.",
            "observation_rendering": "Realizes observations from a world "
            "representation or upstream specification.",
            "controlled_rendering": "Tests or constructs observation rendering "
            "controlled by explicit inputs.",
            "visual_reconstruction": "Recovers scene structure or motion from observed visual data.",
            "system_identification": "Infers mechanisms or parameters of a dynamical "
            "system from observations or interventions.",
            "physical_parameter_identification": "Estimates physical parameters from observed behavior.",
            "rule_induction": "Recovers executable rules or transitions from examples or other evidence.",
            "execution_prediction": "Predicts program or environment execution outcomes.",
            "software_reconstruction": "Reconstructs executable software-environment behavior from examples.",
            "planning": "Uses world or environment models to choose actions or plans.",
            "supervision": "Uses a program or world to provide learning targets, "
            "rewards or structured context.",
            "experience_generation": "Generates experience or trajectories for a "
            "learning or decision system.",
            "environment_construction": "Constructs an environment in which a "
            "learner can act and receive outcomes.",
            "verification": "Checks behavior, artifacts or model validity against documented criteria.",
            "executable_verification": "Uses executable checks or environments to "
            "establish verification evidence.",
        },
        "parents": {
            "physical_parameter_identification": "system_identification",
            "controlled_rendering": "observation_rendering",
            "executable_verification": "verification",
        },
    },
    "work_domain": {
        "values": {
            "general": "General / open-ended worlds",
            "physical": "Physical phenomena",
            "embodied": "Embodied / robotics",
            "games": "Games / rule systems",
            "video": "Video / visual generation",
            "software": "Software / computational environments",
        },
        "definitions": {
            "general": "Addresses general or open-ended world construction or modeling across domains.",
            "physical": "Investigates physical phenomena, numerical "
            "simulation or recovery of physical mechanisms.",
            "embodied": "Addresses robots, embodied agents or physical action and perception tasks.",
            "games": "Addresses games, rule-driven interactive environments or game mechanics.",
            "video": "Addresses visual or video observation generation, "
            "editing or rendering as an application.",
            "software": "Addresses software, computational execution state or "
            "application behavior as an environment.",
        },
        "excludes": {
            "video": ["A robotics paper with video illustrations only."],
            "games": ["Evaluation on general software benchmarks without game mechanics."],
            "general": ["A method tested only in a single specific domain."],
        },
    },
}
