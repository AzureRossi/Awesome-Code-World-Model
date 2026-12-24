"""Model-scoped training stages and explicit referenced dataset uses."""

from typing import Annotated, Self

from pydantic import MISSING, ConfigDict, Field, model_validator

from cwm.schema.common import EvidenceRef, FactWithNote, LocalId, Text, Unique
from cwm.schema.terms.training_data import (
    DataDisclosure,
    ParameterUpdate,
    RatioBasis,
    TrainingKind,
    TrainingMethod,
    TrainingStatus,
)


class TrainingDataUse(FactWithNote):
    model_config = ConfigDict(
        json_schema_extra={
            "dependentRequired": {"sampling_ratio": ["ratio_basis"], "ratio_basis": ["sampling_ratio"]}
        }
    )

    dataset: LocalId = Field(
        description="Local ID of an input to this stage. A sampling ratio needs a recorded basis."
    )
    subset: Text | MISSING = Field(
        default=MISSING,
        description="Named subset used in this stage, when known.",
    )
    sampling_ratio: Annotated[int, Field(ge=0, le=1)] | Annotated[float, Field(ge=0, le=1)] | MISSING = Field(
        default=MISSING, description="Sample share or probability as a fraction of one."
    )
    ratio_basis: RatioBasis | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING

    @model_validator(mode="after")
    def ratio(self) -> Self:
        if ("ratio_basis" in self.present_fields) != ("sampling_ratio" in self.present_fields):
            raise ValueError("Sampling ratio and basis must be provided together")
        return self


class ModelUpdate(FactWithNote):
    model: LocalId
    methods: Unique[ParameterUpdate]
    evidence: EvidenceRef | MISSING = MISSING


class TrainingStage(FactWithNote):
    model_config = ConfigDict(
        json_schema_extra={
            "allOf": [
                {
                    "if": {
                        "properties": {"data_disclosure": {"const": "complete"}},
                        "required": ["data_disclosure"],
                    },
                    "then": {"required": ["data"]},
                },
                {
                    "if": {
                        "properties": {"sampling_complete": {"const": True}},
                        "required": ["sampling_complete"],
                    },
                    "then": {"required": ["data"]},
                },
            ],
        }
    )

    id: LocalId
    models: Unique[LocalId] = Field(
        description="Participating models, including teachers and frozen models. Record parameter updates separately."
    )
    kind: TrainingKind | MISSING = MISSING
    methods: Unique[TrainingMethod] | MISSING = MISSING
    parameter_updates_by_model: Unique[ModelUpdate] | MISSING = Field(
        default=MISSING,
        description="Parameter updates established for each named participating model. "
        "Omission for a model means its updates are unrecorded.",
    )
    data: Unique[TrainingDataUse] | MISSING = MISSING
    data_disclosure: DataDisclosure | MISSING = Field(
        default=MISSING,
        description="Completeness of disclosed training data sources.",
    )
    sampling_complete: bool | MISSING = Field(
        default=MISSING, description="Whether the sampling distribution is explicitly declared complete."
    )
    evidence: EvidenceRef | MISSING = MISSING

    @model_validator(mode="after")
    def complete_data(self) -> Self:
        if (self.data_disclosure == "complete" or self.sampling_complete is True) and self.data is MISSING:
            raise ValueError("Complete disclosure or sampling requires a data list")
        return self


class Training(FactWithNote):
    status: TrainingStatus | MISSING = MISSING
    stages: Unique[TrainingStage] | MISSING = Field(
        default=MISSING,
        description="Training stages in the order described by the paper.",
    )
    reported_methods: Unique[TrainingMethod] | MISSING = Field(
        default=MISSING,
        description="Methods explicitly reported without attribution to known stages.",
    )
    evidence: EvidenceRef | MISSING = MISSING
