"""Shared source scalar types, evidence, and review scope."""

import re
from datetime import date
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import (
    MISSING,
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    Tag,
    TypeAdapter,
    ValidationError,
    model_validator,
)
from pydantic_core import PydanticCustomError

from cwm.schema.terms.verification import CoverageScope

# JSON Schema also runs in JavaScript, where Python's \Z is unavailable.
# Unlike $, this rejects a trailing newline in both engines.
STRICT_END = r"(?![\s\S])"

type Text = Annotated[str, Field(min_length=1, pattern=re.compile(r"\S"))]
type LocalId = Annotated[str, Field(pattern=re.compile(r"^[a-z0-9]+(?:[_-][a-z0-9]+)*" + STRICT_END))]
PAPER_ID_PATTERN = r"[a-z0-9]+(?:-[a-z0-9]+)*"
PAPER_PATH = re.compile(rf"data/papers/({PAPER_ID_PATTERN})\.yaml")
type PaperId = Annotated[str, Field(pattern=re.compile("^" + PAPER_ID_PATTERN + STRICT_END))]
REPOSITORY_NAME_PATTERN = r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+"
HTTPS_URL_PATTERN = r"^https://[^/?#@\s\\\x00-\x1f\x7f]+(?:[/?#][^\s\\\x00-\x1f\x7f]*)?" + STRICT_END


def validate_https_url(value: str) -> str:
    """Check the parsed authority without rewriting its source spelling."""
    try:
        parsed = urlsplit(value)
        if parsed.hostname and parsed.username is None and (parsed.port is None or parsed.port > 0):
            return value
    except ValueError:
        pass
    raise PydanticCustomError("https_url", "Expected safe HTTPS URL")


type HttpsUrl = Annotated[
    str,
    Field(pattern=re.compile(HTTPS_URL_PATTERN), json_schema_extra={"format": "uri"}),
    AfterValidator(validate_https_url),
]


_HTTPS_URL = TypeAdapter(HttpsUrl, config=ConfigDict(strict=True))


def secure_url(value: str) -> bool:
    """Use the source URL type to check an unparsed submission link."""
    try:
        _HTTPS_URL.validate_python(value)
    except ValidationError:
        return False
    return True


def iso_date(value: str) -> str:
    date.fromisoformat(value)
    return value


type SourceDate = Annotated[
    str,
    Field(
        pattern=re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}" + STRICT_END), json_schema_extra={"format": "date"}
    ),
    AfterValidator(iso_date),
]


def unique_items(values: list) -> list:
    # Preserve source order and use JSON-style value equality, including object rows.
    duplicate = (
        len(set(values)) != len(values)
        if all(isinstance(value, str) for value in values)
        else any(value in values[:i] for i, value in enumerate(values))
    )
    if duplicate:
        raise ValueError("Array items must be unique")
    return values


type Nonempty[T] = Annotated[list[T], Field(min_length=1)]
type Distinct[T] = Annotated[
    list[T], Field(json_schema_extra={"uniqueItems": True}), AfterValidator(unique_items)
]
type Unique[T] = Annotated[
    list[T], Field(min_length=1, json_schema_extra={"uniqueItems": True}), AfterValidator(unique_items)
]


class SourceModel(BaseModel):
    """A source mapping with exact types and closed fields."""

    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False, regex_engine="python-re")

    @property
    def present_fields(self) -> set[str]:
        """Fields that survive serialization, including explicit null values."""
        return {name for name in self.model_fields_set if getattr(self, name) is not MISSING}


class NonemptyRecord(SourceModel):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})

    @model_validator(mode="after")
    def nonempty(self) -> Self:
        if not self.present_fields:
            raise ValueError(f"Supply at least one field for {type(self).__name__}")
        return self


class FactWithNote(SourceModel):
    """Optional context supplements structured facts and never substitutes for evidence."""

    note: Text | MISSING = MISSING


class Evidence(SourceModel):
    source: HttpsUrl
    location: Text = Field(description="Section, table, page or precise location in the inspected source.")
    checked: SourceDate
    note: Text | MISSING = MISSING


type EvidenceRef = Annotated[Evidence, Tag("single-source")] | Annotated[Unique[Evidence], Tag("source-list")]


ModuleStatus = Literal["not_checked", "partial", "reviewed", "not_applicable"]


class ModuleReview(SourceModel):
    """Partial, reviewed and inapplicable modules require explicit scope and evidence."""

    model_config = ConfigDict(
        json_schema_extra={
            "if": {"properties": {"status": {"not": {"const": "not_checked"}}}},
            "then": {"required": ["scope", "evidence"]},
        }
    )

    status: ModuleStatus = Field(json_schema_extra={"vocabulary": "module_status"})
    scope: Unique[CoverageScope] | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING
    note: Text | MISSING = MISSING

    @model_validator(mode="after")
    def reviewed_scope(self) -> Self:
        if self.status != "not_checked" and not {"scope", "evidence"} <= self.present_fields:
            raise ValueError("Supply scope and evidence for inspected modules")
        return self


class ModuleCoverage(NonemptyRecord):
    """Independent module-level review; absence means unrecorded."""

    bibliography: ModuleReview | MISSING = MISSING
    classification: ModuleReview | MISSING = MISSING
    resources: ModuleReview | MISSING = MISSING
    technical_details: ModuleReview | MISSING = MISSING
    evaluations: ModuleReview | MISSING = MISSING
