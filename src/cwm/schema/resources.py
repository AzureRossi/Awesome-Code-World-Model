"""External resources and historical release facts."""

from typing import Literal, Self

from pydantic import MISSING, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError

from cwm.schema.common import Annotatable, EvidenceRef, HttpsUrl, LocalId, SourceDate, SourceModel, Text
from cwm.schema.terms.resources import Reachability, ReleaseAccess, ReleaseCoverage, ReleasePlan, ResourceRole


class Resource(Annotatable):
    model_config = ConfigDict(json_schema_extra={"dependentRequired": {"reachability": ["checked"]}})

    id: LocalId
    kind: Literal["paper", "project", "code", "hf_paper", "weights", "data", "demo", "blog", "docs"] = Field(
        description="Paper denotes an alternate, non-derivable publication link."
    )
    url: HttpsUrl
    provenance: HttpsUrl
    note: Text | MISSING = MISSING
    role: ResourceRole | MISSING = Field(
        default=MISSING,
        description="Source-established role of the resource.",
    )
    reachability: Reachability | MISSING = Field(
        default=MISSING,
        description="Observed reachability, independent of release and access.",
    )
    checked: SourceDate | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING

    @model_validator(mode="after")
    def reachability_date(self) -> Self:
        if self.reachability is not MISSING and self.checked is MISSING:
            raise PydanticCustomError("reachability_date", "Link reachability requires a check date")
        return self


_CONFIRMED_RELEASE_FIELDS = ("coverage", "access", "released_on")
_RELEASE_REQUIRED = ("coverage", "access")
_INAPPLICABLE_RELEASE_FIELDS = ("released", *_CONFIRMED_RELEASE_FIELDS, "plan", "resource")
_EXPLICIT_PLANS = ("announced", "explicitly_not_planned")

# Keep these local constraints in the external schema as well as in the validator.
_RELEASE_CONDITIONS = {
    "minProperties": 1,
    "allOf": [
        {
            "if": {"properties": {"applicable": {"const": False}}, "required": ["applicable"]},
            "then": {"not": {"anyOf": [{"required": [f]} for f in _INAPPLICABLE_RELEASE_FIELDS]}},
        },
        {
            "if": {"properties": {"released": {"const": True}}, "required": ["released"]},
            "then": {"required": list(_RELEASE_REQUIRED)},
            "else": {"not": {"anyOf": [{"required": [f]} for f in _CONFIRMED_RELEASE_FIELDS]}},
        },
        {
            "if": {"required": ["plan"]},
            "then": {
                "anyOf": [
                    {"properties": {"released": {"const": False}}, "required": ["released"]},
                    {
                        "properties": {"released": {"const": True}, "coverage": {"const": "partial"}},
                        "required": ["released", "coverage"],
                    },
                ]
            },
        },
        {
            "if": {
                "properties": {"plan": {"enum": list(_EXPLICIT_PLANS)}},
                "required": ["plan"],
            },
            "then": {"required": ["evidence"]},
        },
    ],
}


class Release(SourceModel):
    """Historical release, coverage and access independently of current availability."""

    model_config = ConfigDict(json_schema_extra=_RELEASE_CONDITIONS)

    applicable: bool | MISSING = Field(
        default=MISSING, description="False precludes release status, access and plan."
    )
    released: bool | None | MISSING = Field(
        default=MISSING, description="Historical fact; null means checked but undetermined."
    )
    coverage: ReleaseCoverage | MISSING = Field(
        default=MISSING,
        description="Extent of confirmed release, independent of rights and availability.",
    )
    access: ReleaseAccess | MISSING = Field(
        default=MISSING,
        description="Access rights when released, independent of reachability.",
    )
    plan: ReleasePlan | MISSING = Field(
        default=MISSING,
        description="For unreleased or partial releases; explicit plans and refusals require evidence.",
    )
    resource: LocalId | MISSING = MISSING
    released_on: SourceDate | MISSING = MISSING
    evidence: EvidenceRef | MISSING = MISSING

    @model_validator(mode="after")
    def release_status(self) -> Self:
        fields = self.present_fields
        if not fields:
            raise ValueError("Supply at least one release fact")
        if self.applicable is False and fields.intersection(_INAPPLICABLE_RELEASE_FIELDS):
            raise ValueError("Inapplicable release cannot have status, access or plan")
        if self.released is True:
            if not fields.issuperset(_RELEASE_REQUIRED):
                raise ValueError("Released materials require coverage and access")
        elif fields.intersection(_CONFIRMED_RELEASE_FIELDS):
            raise ValueError("Coverage, access and release date require confirmed release")
        if "plan" in fields and not (
            self.released is False or self.released is True and self.coverage == "partial"
        ):
            raise ValueError("Plans apply to unreleased or partially released materials")
        if self.plan in _EXPLICIT_PLANS and "evidence" not in fields:
            raise ValueError("An explicit release plan requires direct evidence")
        return self
