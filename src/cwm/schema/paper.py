"""Paper records and the explicitly writable fact patch supplied by intake."""

from typing import Annotated, Literal

from pydantic import MISSING, ConfigDict, Field

from cwm.schema.common import (
    Distinct,
    EvidenceRef,
    HttpsUrl,
    ModuleCoverage,
    Nonempty,
    PaperId,
    SourceDate,
    SourceModel,
    Text,
    Unique,
)
from cwm.schema.details import TechnicalDetails
from cwm.schema.identity import IdentifierSet, PublicationRecord, Relation
from cwm.schema.resources import Resource
from cwm.schema.taxonomy import Membership
from cwm.schema.technical import Component
from cwm.schema.terms.classification import Task, TrackKind, WorkDomain

DateBasis = Literal["arxiv_first_submission", "unknown", "official_release"]
type FirstPublicDate = Annotated[
    SourceDate | None, Field(description="Earliest public release, including preprints.")
]
type AbstractText = Annotated[str, Field(description="Original abstract.")]


class AuthorStatement(SourceModel):
    kind: Literal["author_statement"]
    speaker: Text
    scope: Text
    claim: Text
    evidence: EvidenceRef


class Track(SourceModel):
    """Main research output and optional additional outputs; use the track vocabulary."""

    primary: TrackKind
    secondary: Unique[TrackKind] | MISSING = Field(
        default=MISSING,
        description="Additional tracks excluding the primary track.",
    )


class Verification(SourceModel):
    basis: Literal["primary_metadata", "primary_abstract", "official_project", "full_text"]
    checked: SourceDate
    source: HttpsUrl = Field(
        description="Primary source for this check. Field evidence may have a narrower scope."
    )
    reading_scope: Text | MISSING = MISSING


class PaperFacts(SourceModel):
    """Evidence-backed facts open to proposal; omitted fields are unchanged."""

    tldr: Text | MISSING = MISSING
    taxonomy: Distinct[Membership] | MISSING = Field(
        default=MISSING,
        description="Research topics covered by the paper.",
    )
    technical_details: TechnicalDetails | MISSING = MISSING
    institutions: Unique[Text] | MISSING = MISSING
    tasks: Distinct[Task] | MISSING = Field(
        default=MISSING,
        description="Problems the paper addresses.",
    )
    domains: Unique[WorkDomain] | MISSING = Field(
        default=MISSING,
        description="Application domains covered by the paper.",
    )
    track: Track | MISSING = Field(
        default=MISSING,
        description="Primary and secondary contributions introduced by the paper.",
    )
    contributions: Unique[Text] | MISSING = Field(
        default=MISSING, description="Contribution highlights in display order."
    )
    components: Distinct[Component] | MISSING = Field(
        default=MISSING,
        description="Release status and access for each component, verified against its contents.",
    )
    module_coverage: ModuleCoverage | MISSING = Field(
        default=MISSING,
        description="A reviewed scope needs independent human confirmation. Omission means unrecorded.",
    )
    resources: Nonempty[Resource] | MISSING = MISSING
    resources_checked: SourceDate | MISSING = MISSING
    resources_note: Text | MISSING = MISSING
    identifiers: IdentifierSet | MISSING = MISSING
    publications: Unique[PublicationRecord] | MISSING = Field(
        default=MISSING, description="Publication history with the preferred citation first."
    )
    relations: Unique[Relation] | MISSING = Field(
        default=MISSING,
        description="Explicit citations or dependencies, distinct from experimental baselines.",
    )


class PaperPatch(PaperFacts):
    """A partial proposal when trusted bibliography has not been supplied."""

    title: Text | MISSING = MISSING
    authors: list[Text] | MISSING = MISSING
    published: FirstPublicDate | MISSING = MISSING
    date_basis: DateBasis | MISSING = MISSING
    abstract: AbstractText | MISSING = MISSING


class DraftPaper(PaperFacts):
    """Record with required identity and verification; classification may be uncollected."""

    id: PaperId = Field(description="Permanent work ID and filename stem across all versions.")
    title: Text
    short_title: Text
    authors: list[Text]
    published: FirstPublicDate
    date_basis: DateBasis
    abstract: AbstractText | MISSING = MISSING
    verification: Verification
    added: SourceDate = Field(description="Date added to the catalog.")
    author_statements: Unique[AuthorStatement] | MISSING = Field(
        default=MISSING, description="Public attributed clarifications, independently reviewed."
    )


class Paper(DraftPaper):
    """One permanent record per independent work. Missing optional facts are uncollected.

    Cross-reference and vocabulary checks use the complete catalog.
    """

    model_config = ConfigDict(
        title="Paper record", json_schema_extra={"$schema": "https://json-schema.org/draft/2020-12/schema"}
    )

    tldr: Text
