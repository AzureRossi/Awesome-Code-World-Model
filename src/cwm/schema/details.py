"""Technical Details modules, field groups and work-level descriptors."""

from typing import Annotated, Self

from pydantic import MISSING, AfterValidator, ConfigDict, Field, WithJsonSchema, model_validator

from cwm.schema.common import Annotatable, Distinct, EvidenceRef, LocalId, SourceModel, Text, Unique
from cwm.schema.datasets import Dataset
from cwm.schema.evaluation import Benchmark, Evaluation
from cwm.schema.technical import CodeUsage, Conditioning, Memory, Model, Proxy, WorldState
from cwm.schema.terms.program import AgentStrategy
from cwm.schema.terms.rendering import Delivery
from cwm.schema.terms.reported import (
    WorkCodeRole,
    WorkDynamics,
    WorkEvaluation,
    WorkFeedback,
    WorkInteraction,
    WorkRepresentation,
)
from cwm.schema.terms.training_data import Modality
from cwm.schema.terms.world_modeling import FeedbackSignal, ReconstructionMethod
from cwm.schema.training import Training


def integral_count(value: int | float) -> int | float:
    if value != int(value):
        raise ValueError("Expected an integral frame or step count")
    return value


type PositiveCount = Annotated[
    int | float,
    Field(gt=0),
    AfterValidator(integral_count),
    WithJsonSchema({"type": "integer", "exclusiveMinimum": 0}),
]


class Acceleration(Annotatable):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})

    models: Unique[LocalId] | MISSING = MISSING
    world_states: Unique[LocalId] | MISSING = MISSING
    video_configurations: Unique[LocalId] | MISSING = MISSING
    supported: bool | None | MISSING = MISSING
    techniques: list[str] | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING
    sampling_steps: PositiveCount | MISSING = MISSING
    few_step_distillation: bool | None | MISSING = MISSING
    causal_distillation: bool | None | MISSING = MISSING
    cache: Text | MISSING = MISSING
    sparse_attention: Text | MISSING = MISSING
    quantization: Text | MISSING = MISSING

    @model_validator(mode="after")
    def nonempty(self) -> Self:
        if not self.present_fields:
            raise ValueError("Supply at least one acceleration fact")
        return self


class WorldRepresentation(SourceModel):
    representations: Unique[WorkRepresentation] | MISSING = MISSING
    dynamics: Unique[WorkDynamics] | MISSING = MISSING


class AgenticConstruction(Annotatable):
    models: Unique[LocalId] | MISSING = MISSING
    strategy: Unique[AgentStrategy] | MISSING = MISSING
    feedback: Unique[FeedbackSignal] | MISSING = MISSING
    planning: Text | MISSING = MISSING
    tools: Unique[Text] | MISSING = MISSING
    execution_environment: Text | MISSING = MISSING
    refinement: Text | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING


type PositiveNumber = Annotated[int, Field(gt=0)] | Annotated[float, Field(gt=0)]


class VideoConfiguration(Annotatable):
    id: LocalId | MISSING = MISSING
    models: Unique[LocalId] | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING
    delivery: Unique[Delivery] | MISSING = MISSING
    streaming: bool | None | MISSING = MISSING
    real_time: bool | None | MISSING = MISSING
    granularity: Text | MISSING = MISSING
    context: Text | MISSING = MISSING
    context_frames: PositiveCount | MISSING = MISSING
    chunk_frames: PositiveCount | MISSING = MISSING
    resolution: Text | MISSING = MISSING
    duration_seconds: PositiveNumber | MISSING = Field(default=MISSING, json_schema_extra={"unit": "seconds"})
    generation_throughput: PositiveNumber | MISSING = Field(
        default=MISSING,
        json_schema_extra={"unit": "frames/s"},
        description="Measured generation throughput in the documented configuration; independent of video playback rate.",
    )
    frame_rate: PositiveNumber | MISSING = Field(default=MISSING, json_schema_extra={"unit": "frames/s"})
    decoding: Text | MISSING = MISSING
    transport: Text | MISSING = MISSING


class VideoGeneration(Annotatable):
    models: Unique[LocalId] | MISSING = MISSING
    configurations: Unique[VideoConfiguration] | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING


class Simulation(Annotatable):
    models: Unique[LocalId] | MISSING = MISSING
    world_states: Unique[LocalId] | MISSING = MISSING
    engines: Unique[Text] | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    solvers: Unique[Text] | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    mechanism: Text | MISSING = MISSING
    contact: Text | MISSING = MISSING
    joint_constraints: Text | MISSING = MISSING
    parameters: Text | MISSING = MISSING
    constraints: Text | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING


class Reconstruction(Annotatable):
    models: Unique[LocalId] | MISSING = MISSING
    world_states: Unique[LocalId] | MISSING = MISSING
    observations: Unique[Modality] | MISSING = MISSING
    target: Text | MISSING = MISSING
    geometry: Text | MISSING = MISSING
    parameter_estimation: Text | MISSING = MISSING
    optimization: Text | MISSING = MISSING
    methods: Unique[ReconstructionMethod] | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING


# These are reading and query navigation groups; review scopes are independent.
TECHNICAL_GROUPS = {
    "World Modeling": ("world_states", "simulation", "reconstruction"),
    "Model Architecture": ("models", "memory", "acceleration", "base_model_names"),
    "Rendering & Conditioning": ("proxies", "conditioning", "video_generation"),
    "Program & Agent": ("code_usage", "agentic_construction", "frameworks"),
    "Training & Data": ("training", "datasets"),
    "Evaluation": ("benchmarks", "evaluations", "performance_note"),
}
REPORTED_FIELDS = (
    "code_roles",
    "world_representation",
    "refinement_signals",
    "interaction",
    "evaluation_targets",
)


class TechnicalDetails(Annotatable):
    """Technical details of the work."""

    world_states: Distinct[WorldState] | MISSING = MISSING
    simulation: Distinct[Simulation] | MISSING = MISSING
    reconstruction: Distinct[Reconstruction] | MISSING = MISSING
    models: Distinct[Model] | MISSING = MISSING
    memory: Distinct[Memory] | MISSING = MISSING
    acceleration: Distinct[Acceleration] | MISSING = MISSING
    base_model_names: Unique[Text] | MISSING = Field(
        default=MISSING,
        json_schema_extra={"reference_name": True},
        description="Base models named without a specific role.",
    )
    proxies: Distinct[Proxy] | MISSING = MISSING
    conditioning: Distinct[Conditioning] | MISSING = MISSING
    video_generation: VideoGeneration | MISSING = MISSING
    code_usage: Distinct[CodeUsage] | MISSING = MISSING
    agentic_construction: AgenticConstruction | MISSING = MISSING
    frameworks: Unique[Text] | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    training: Training | MISSING = MISSING
    datasets: Distinct[Dataset] | MISSING = MISSING
    benchmarks: Distinct[Benchmark] | MISSING = MISSING
    evaluations: Distinct[Evaluation] | MISSING = MISSING
    performance_note: Text | MISSING = MISSING

    # Preserve coarse facts until each work is re-read. Never resolve these into precise object records.
    code_roles: Unique[WorkCodeRole] | MISSING = Field(
        default=MISSING, description="Roles of code across the paper."
    )
    world_representation: WorldRepresentation | MISSING = Field(
        default=MISSING, description="World representations and dynamics across the paper."
    )
    refinement_signals: Unique[WorkFeedback] | MISSING = Field(
        default=MISSING, description="Signals used to refine the program."
    )
    interaction: Unique[WorkInteraction] | MISSING = Field(
        default=MISSING, description="Interaction modes described in the paper."
    )
    evaluation_targets: Unique[WorkEvaluation] | MISSING = Field(
        default=MISSING,
        description="Properties measured in the experiments.",
    )
