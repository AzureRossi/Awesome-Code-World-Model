"""Dataset attribution, scale measures and subset-specific release facts."""

from typing import Annotated, Literal

from pydantic import MISSING, Field

from cwm.schema.common import Annotatable, Distinct, EvidenceRef, LocalId, SourceModel, Text, Unique
from cwm.schema.resources import Release
from cwm.schema.taxonomy import Membership
from cwm.schema.terms.resources import ReleaseCoverage
from cwm.schema.terms.training_data import DatasetAccess, DatasetPurpose, Modality, ScaleUnit

# Scale values must remain interoperable with the browser's numeric representation.
MAX_QUANTITY = 2**53 - 1
type Quantity = Annotated[int, Field(ge=0, le=MAX_QUANTITY)] | Annotated[float, Field(ge=0, le=MAX_QUANTITY)]


class ScaleContext(SourceModel):
    unit: ScaleUnit
    scope: Text | MISSING = MISSING
    purpose: DatasetPurpose | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING


class PointScale(ScaleContext):
    qualifier: Literal["exact", "approximate"] = Field(json_schema_extra={"vocabulary": "scale_qualifier"})
    value: Quantity


class LowerBoundScale(ScaleContext):
    qualifier: Literal["at_least"] = Field(json_schema_extra={"vocabulary": "scale_qualifier"})
    minimum: Quantity


class UpperBoundScale(ScaleContext):
    qualifier: Literal["at_most"] = Field(json_schema_extra={"vocabulary": "scale_qualifier"})
    maximum: Quantity


class RangeScale(ScaleContext):
    qualifier: Literal["range"] = Field(json_schema_extra={"vocabulary": "scale_qualifier"})
    minimum: Quantity
    maximum: Quantity


type Scale = Annotated[
    PointScale | LowerBoundScale | UpperBoundScale | RangeScale, Field(discriminator="qualifier")
]


class DatasetRelease(Release):
    """Release of an established named scope within this dataset."""

    subset: Text = Field(description="Release label for the full dataset or a named subset of this edition.")
    purpose: Unique[DatasetPurpose] | MISSING = MISSING
    scale: Unique[Scale] | MISSING = MISSING


class Dataset(Annotatable):
    taxonomy: Distinct[Membership] | MISSING = MISSING
    id: LocalId = Field(description="Stable dataset ID used by training and evaluation references.")
    name: Annotated[str, Field(min_length=1)] = Field(json_schema_extra={"reference_name": True})
    origin: Literal["new", "existing"] | MISSING = MISSING
    access: DatasetAccess | MISSING = Field(
        default=MISSING,
        description="Access to the dataset itself, independent of evaluation releases.",
    )
    coverage: ReleaseCoverage | MISSING = MISSING
    scale: Unique[Scale] | MISSING = Field(
        default=MISSING, description="Measures comparable only within matching unit, use and scope."
    )
    parent: LocalId | MISSING = Field(
        default=MISSING,
        description="ID of the dataset documented as containing this one.",
    )
    version: Text | MISSING = Field(
        default=MISSING,
        description="Dataset edition or version.",
    )
    purpose: Unique[DatasetPurpose] | MISSING = Field(
        default=MISSING,
        description="Documented dataset purpose; actual training use is represented by stages.",
    )
    modalities: Unique[Modality] | MISSING = MISSING
    annotations: Unique[Text] | MISSING = MISSING
    paired_with: Unique[LocalId] | MISSING = MISSING
    license: Text | MISSING = MISSING
    exclusions: Unique[Text] | MISSING = MISSING
    releases: Unique[DatasetRelease] | MISSING = MISSING
    resource: LocalId | None | MISSING = Field(
        default=MISSING, description="Registered data resource ID; null indicates an unresolved link."
    )
    evidence: EvidenceRef | MISSING = MISSING
    scale_note: Text | None | MISSING = Field(
        default=MISSING, description="Uncaptured scale description; null records unresolved scale."
    )
