"""Controlled terms for verification."""

from typing import Annotated, Literal

from pydantic import Field

type CoverageScope = Annotated[
    Literal["abstract", "full_text", "official_resources", "data_card", "model_card"],
    Field(json_schema_extra={"vocabulary": "coverage_scope"}),
]

MISSING_STATES = {
    "unrecorded": "Field omitted; the fact has not been collected.",
    "unknown": "Checked sources do not establish the value.",
    "not_reported": "Checked relevant sources have not disclosed the fact.",
    "not_applicable": "The fact falls outside the documented context.",
    "false": "Explicitly confirmed negative in boolean facts.",
    "null": "Checked but undetermined in nullable boolean facts.",
}

TERMS = {
    "module_status": {
        "values": {
            "not_checked": "Not checked",
            "partial": "Partially reviewed",
            "reviewed": "Reviewed",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "not_checked": "Module has not been inspected.",
            "partial": "Part of the module has been checked against "
            "evidence; scope states what was examined.",
            "reviewed": "Independently human-confirmed module review for "
            "the exact stated scope and revision.",
            "not_applicable": "The inspected sources establish that the "
            "module is outside the documented scope.",
        },
    },
    "coverage_scope": {
        "values": {
            "abstract": "Abstract",
            "full_text": "Full text",
            "official_resources": "Official resources",
            "data_card": "Data card",
            "model_card": "Model card",
        }
    },
}
