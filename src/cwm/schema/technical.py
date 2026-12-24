"""Models, components, conditioning, code roles, worlds and proxies."""

from pydantic import MISSING, Field

from cwm.schema.common import EvidenceRef, FactWithNote, LocalId, SourceModel, Text, Unique
from cwm.schema.resources import Release
from cwm.schema.terms.architecture import ModelRole, VideoParadigm
from cwm.schema.terms.program import CodeOrigin, CodeRole, CodeStage
from cwm.schema.terms.rendering import (
    ConditionRole,
    ConditionSignal,
    ConditionStage,
    ConditionTiming,
    Delivery,
    InjectionMethod,
    ProxyRendering,
    ProxySource,
)
from cwm.schema.terms.resources import ComponentKind
from cwm.schema.terms.training_data import Modality
from cwm.schema.terms.world_modeling import (
    Dynamics,
    FeedbackSignal,
    Interaction,
    ObservationAccess,
    Observer,
    PersistenceScope,
    StateOwner,
    StateRepresentation,
    Stochasticity,
    Writeback,
)


class Component(FactWithNote):
    id: LocalId
    kind: ComponentKind
    resource: LocalId | MISSING = MISSING
    model: LocalId | MISSING = MISSING
    release: Release | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING


class Model(FactWithNote):
    id: LocalId
    roles: Unique[ModelRole] | MISSING = Field(
        default=MISSING,
        description="Roles this model performs.",
    )
    name: Text | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    family: Text | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    version: Text | MISSING = MISSING
    architecture: Text | MISSING = MISSING
    backbones: Unique[Text] | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    paradigm: Unique[VideoParadigm] | MISSING = MISSING
    bidirectional_context: bool | None | MISSING = MISSING
    frozen: bool | None | MISSING = Field(
        default=MISSING,
        description="Whether all model parameters, including adapters, stay frozen.",
    )
    base_models: Unique[Text] | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    frameworks: Unique[Text] | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    generates: Unique[Modality] | MISSING = MISSING
    autoregressive: bool | None | MISSING = MISSING
    causal: bool | None | MISSING = Field(
        default=MISSING,
        description="Whether inference uses only current and past inputs.",
    )
    streaming: bool | None | MISSING = Field(
        default=MISSING,
        description="Whether the model generates output incrementally.",
    )
    delivery: Unique[Delivery] | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING


class Conditioning(FactWithNote):
    target: LocalId = Field(description="Local ID of the model consuming the signal.")
    signal: ConditionSignal
    role: ConditionRole | MISSING = MISSING
    stages: Unique[ConditionStage] = Field(
        description="Stages that actually use this relation; separate relations when timing or methods differ."
    )
    timing: ConditionTiming | MISSING = Field(
        default=MISSING,
        description="When the signal is produced relative to its consuming run, independent of streaming input delivery.",
    )
    injection_methods: Unique[InjectionMethod] | MISSING = MISSING
    injection: Text | MISSING = Field(
        default=MISSING, description="Specific implementation details of signal injection."
    )
    purpose: Text | MISSING = Field(
        default=MISSING, description="Documented control or supervision objective."
    )
    configuration: LocalId | MISSING = Field(
        default=MISSING, description="Relevant video generation configuration, if scoped to one."
    )
    proxy: LocalId | MISSING = MISSING
    source_model: LocalId | MISSING = Field(
        default=MISSING,
        description="Direct producing model when the signal is supplied without an intermediate proxy.",
    )
    evidence: EvidenceRef | MISSING = MISSING
    required: bool | None | MISSING = Field(
        default=MISSING, description="Omitted is uncollected; null is checked but undetermined."
    )


class CodeUsage(FactWithNote):
    """A specific functional use of executable code and its stage and object scope."""

    id: LocalId | MISSING = MISSING
    role: CodeRole
    stages: Unique[CodeStage]
    origin: CodeOrigin | MISSING = MISSING
    component: LocalId | MISSING = MISSING
    model: LocalId | MISSING = MISSING
    world_state: LocalId | MISSING = MISSING
    proxy: LocalId | MISSING = MISSING
    languages: Unique[Text] | MISSING = MISSING
    engines: Unique[Text] | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    evidence: EvidenceRef | MISSING = MISSING


class Feedback(SourceModel):
    signal: FeedbackSignal
    target: Text
    evidence: EvidenceRef | MISSING = MISSING


class Memory(FactWithNote):
    """Memory mechanism, including what is retained and how it is accessed; separate from authoritative state and compute reuse."""

    models: Unique[LocalId] | MISSING = MISSING
    world_states: Unique[LocalId] | MISSING = MISSING
    representation: Text | MISSING = MISSING
    content: Text | MISSING = MISSING
    mechanism: Text | MISSING = MISSING
    retrieval: Text | MISSING = MISSING
    update: Text | MISSING = MISSING
    read: Text | MISSING = MISSING
    write: Text | MISSING = MISSING
    history_window: Text | MISSING = MISSING
    geometry_index: Text | MISSING = MISSING
    persistence: Text | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING


class Observability(FactWithNote):
    observer: Observer
    access: ObservationAccess = Field(
        description="Access to the complete operative state of the named configuration. Privileged but incomplete access is partial."
    )
    model: LocalId | MISSING = Field(
        default=MISSING, description="Local model ID when the observer is a documented model."
    )
    scope: Text | MISSING = Field(
        default=MISSING,
        description="Inputs and state components available to this observer in the specified setting.",
    )
    evidence: EvidenceRef | MISSING = MISSING


class Persistence(FactWithNote):
    scope: PersistenceScope = Field(
        description="Boundary outside which retention and evolution are evaluated."
    )
    boundary: Text | MISSING = Field(
        default=MISSING, description="Specific region, observer or applicability boundary."
    )
    offscreen_retained: bool | None | MISSING = Field(
        default=MISSING, description="Whether entities survive after leaving the documented scope."
    )
    offscreen_evolves: bool | None | MISSING = Field(
        default=MISSING, description="Whether entities outside that scope continue evolving."
    )
    evidence: EvidenceRef | MISSING = MISSING


class WorldState(FactWithNote):
    """One operative state configuration maintained by the same mechanism and scope."""

    id: LocalId
    scope: Text | MISSING = MISSING
    representation: Unique[StateRepresentation] | MISSING = Field(
        default=MISSING,
        description="Representations that store the state used by the system.",
    )
    ownership: Unique[StateOwner] | MISSING = Field(
        default=MISSING,
        description="Components that commit state updates and maintain the state used in later steps.",
    )
    models: Unique[LocalId] | MISSING = Field(
        default=MISSING, description="Models participating in maintenance or evolution of this state."
    )
    dynamics: Unique[Dynamics] | MISSING = Field(
        default=MISSING,
        description="Mechanisms that advance this state.",
    )
    stochasticity: Stochasticity | MISSING = MISSING
    observability: Unique[Observability] | MISSING = MISSING
    observations: Unique[Modality] | MISSING = Field(
        default=MISSING, description="Modalities available to the observer."
    )
    persistence: Unique[Persistence] | MISSING = MISSING
    writeback: Writeback | MISSING = Field(
        default=MISSING,
        description="Whether generated runtime observations or their render latents update this authoritative state.",
    )
    interaction: Unique[Interaction] | MISSING = MISSING
    feedback: Unique[Feedback] | MISSING = Field(
        default=MISSING,
        description="Feedback used in the runtime interaction loop.",
    )
    evidence: EvidenceRef | MISSING = MISSING


class Proxy(FactWithNote):
    """An intermediate signal-producing artifact. Consumers are bound through Conditioning."""

    id: LocalId
    source: ProxySource | MISSING = MISSING
    representation: Text | MISSING = MISSING
    modalities: Unique[Modality] | MISSING = MISSING
    rendering: ProxyRendering | MISSING = MISSING
    world_states: Unique[LocalId] | MISSING = Field(
        default=MISSING, description="Operative source states used to produce this proxy."
    )
    model: LocalId | MISSING = Field(default=MISSING, description="Upstream producing model, if established.")
    engine: Text | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    evidence: EvidenceRef | MISSING = MISSING
