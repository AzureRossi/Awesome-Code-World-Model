"""Documented protocols, evaluation contexts and actual comparisons."""

from typing import Literal, Self

from pydantic import MISSING, ConfigDict, Field, model_validator

from cwm.schema.common import (
    Distinct,
    EvidenceRef,
    FactWithNote,
    HttpsUrl,
    LocalId,
    PaperId,
    SourceModel,
    Text,
    Unique,
)
from cwm.schema.datasets import Scale
from cwm.schema.identity import Reference
from cwm.schema.taxonomy import Membership
from cwm.schema.terms.evaluation import ComparisonSource, EvaluationRole, EvaluationStage, Generalization
from cwm.schema.terms.training_data import Modality


class Benchmark(FactWithNote):
    taxonomy: Distinct[Membership] | MISSING = MISSING
    id: LocalId = Field(description="Permanent local benchmark protocol ID.")
    name: Text = Field(json_schema_extra={"reference_name": True})
    input: Text
    artifact: Text
    checks: Text
    caveat: Text
    source: HttpsUrl
    stages: Unique[EvaluationStage] | MISSING = MISSING
    reference_basis: Text | MISSING = MISSING
    outputs: Unique[Modality] | MISSING = MISSING
    scale: Unique[Scale] | MISSING = MISSING


class BenchmarkReference(SourceModel):
    paper: PaperId
    benchmark: LocalId


class DatasetReference(SourceModel):
    paper: PaperId
    dataset: LocalId


class Comparison(FactWithNote):
    label: Text = Field(
        json_schema_extra={"reference_name": True},
        description="Full method row name and variant as reported in the experiment.",
    )
    kind: Literal["comparison", "ablation"] | MISSING = Field(
        default=MISSING, description="Omitted denotes an external comparison; ablations are not baselines."
    )
    reference: Reference | MISSING = MISSING
    result_source: ComparisonSource | MISSING = Field(
        default=MISSING,
        description="Whether results were quoted or rerun, if stated.",
    )
    evidence: EvidenceRef | MISSING = MISSING


_CONTEXT_FIELDS = ("suite", "task", "comparisons", "protocol")


class Evaluation(FactWithNote):
    model_config = ConfigDict(json_schema_extra={"anyOf": [{"required": [f]} for f in _CONTEXT_FIELDS]})

    suite: Text | MISSING = Field(default=MISSING, json_schema_extra={"reference_name": True})
    version: Text | MISSING = MISSING
    task: Text | MISSING = MISSING
    split: Text | MISSING = MISSING
    role: EvaluationRole | MISSING = Field(
        default=MISSING,
        description="Only used establishes actual evaluation. Proposed defines a protocol. Omission establishes neither.",
    )
    models: Unique[LocalId] | MISSING = MISSING
    datasets: Unique[LocalId] | MISSING = MISSING
    protocol: BenchmarkReference | MISSING = Field(
        default=MISSING, description="Exact documented benchmark protocol evaluated."
    )
    dataset_refs: Unique[DatasetReference] | MISSING = Field(
        default=MISSING, description="Evaluation datasets from independently identified works."
    )
    stages: Unique[EvaluationStage] | MISSING = MISSING
    generalization: Unique[Generalization] | MISSING = Field(
        default=MISSING, description="Test settings actually documented, regardless of success."
    )
    verification_scope: Text | MISSING = Field(
        default=MISSING,
        description="Specific properties, interventions and checks tested, independent of outcome.",
    )
    comparisons: Unique[Comparison] | MISSING = MISSING
    evidence: EvidenceRef

    @model_validator(mode="after")
    def context(self) -> Self:
        if not self.present_fields.intersection(_CONTEXT_FIELDS):
            raise ValueError("Supply a suite, task, comparison or protocol")
        return self
