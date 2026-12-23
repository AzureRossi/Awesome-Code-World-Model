"""Stable identifiers, references, and ordered publication history."""

from typing import Annotated, Literal, Self

from pydantic import MISSING, AfterValidator, ConfigDict, Field, WithJsonSchema, model_validator

from cwm.schema.common import EvidenceRef, HttpsUrl, LocalId, Nonempty, SourceDate, SourceModel, Text, Unique

type Identifier = Annotated[
    str, Field(min_length=1, description="Stable identifier, optionally a URL or namespaced value.")
]


def integral_year(value: int | float) -> int | float:
    if value != int(value):
        raise ValueError("Expected an integer year")
    return value


type Year = Annotated[
    int | float,
    Field(ge=1, le=9999),
    AfterValidator(integral_year),
    WithJsonSchema({"type": "integer", "minimum": 1, "maximum": 9999}),
]


class IdentifierSet(SourceModel):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})

    arxiv: Unique[Identifier] | MISSING = MISSING
    doi: Unique[Identifier] | MISSING = MISSING
    openreview: Unique[Identifier] | MISSING = MISSING

    @model_validator(mode="after")
    def nonempty(self) -> Self:
        if not self.present_fields:
            raise ValueError("Supply at least one external identifier")
        return self


class Reference(SourceModel):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})

    arxiv: Identifier | MISSING = MISSING
    doi: Identifier | MISSING = MISSING
    openreview: Identifier | MISSING = MISSING
    identifiers: IdentifierSet | MISSING = MISSING

    @model_validator(mode="after")
    def nonempty(self) -> Self:
        if not self.present_fields:
            raise ValueError("Supply at least one external identifier")
        return self


class PublicationRecord(SourceModel):
    model_config = ConfigDict(
        json_schema_extra={
            "dependentRequired": {"provenance": ["source"]},
            "not": {"required": ["source", "resource"]},
        }
    )

    type: Literal["conference", "journal", "workshop", "preprint", "report", "other"]
    venue: Text | MISSING = MISSING
    title: Text | MISSING = MISSING
    authors: Nonempty[Text] | MISSING = MISSING
    year: Year | MISSING = Field(
        default=MISSING, description="Citation year, independent of first online date."
    )
    date: SourceDate | MISSING = Field(default=MISSING, description="Documented date of this publication.")
    updated: SourceDate | None | MISSING = Field(
        default=MISSING, description="Documented version update date."
    )
    arxiv: Identifier | MISSING = MISSING
    doi: Identifier | MISSING = MISSING
    openreview: Identifier | MISSING = MISSING
    identifiers: IdentifierSet | MISSING = MISSING
    version: Text | MISSING = MISSING
    recognition: Unique[Text] | MISSING = MISSING
    source: HttpsUrl | MISSING = Field(
        default=MISSING, description="Primary URL when not derivable from identifiers."
    )
    provenance: HttpsUrl | MISSING = Field(
        default=MISSING, description="Source establishing the publication link."
    )
    resource: LocalId | MISSING = Field(
        default=MISSING, description="Registered resource establishing the publication."
    )
    evidence: EvidenceRef | MISSING = MISSING

    @model_validator(mode="after")
    def publication_link(self) -> Self:
        fields = self.present_fields
        if "provenance" in fields and "source" not in fields:
            raise ValueError("Provenance requires source")
        if {"source", "resource"} <= fields:
            raise ValueError("Use either source or resource")
        return self


class Relation(SourceModel):
    kind: Literal["citation", "dependency"]
    label: Text
    reference: Reference | MISSING = MISSING
    evidence: EvidenceRef
