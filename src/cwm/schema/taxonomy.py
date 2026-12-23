"""Editorial source records, independent of the generated curation index."""

from __future__ import annotations

from typing import Literal, get_args

from pydantic import MISSING, ConfigDict, Field

from cwm.schema.common import LocalId, SourceModel, Text, Unique

Direction = Literal["generation", "understanding", "applications"]
TabId = Literal[Direction, "benchmarks", "datasets", "surveys"]
TAB_IDS = get_args(TabId)
DIRECTIONS = frozenset(get_args(Direction))


class TaxonomyPlacement(SourceModel):
    node: LocalId
    reason: Text | MISSING = MISSING
    order: int | MISSING = Field(default=MISSING, ge=0)


type Membership = LocalId | TaxonomyPlacement


class TaxonomyNode(SourceModel):
    id: LocalId
    title: Text
    content: str | MISSING = Field(
        default=MISSING, description="Optional editorial Markdown; links use paper:ID or topic:ID."
    )
    direction: Direction | MISSING = MISSING
    children: list[TaxonomyNode] | MISSING = MISSING


class TaxonomyTab(SourceModel):
    model_config = ConfigDict(json_schema_extra={"$schema": "https://json-schema.org/draft/2020-12/schema"})

    id: TabId
    title: Text
    content: str | MISSING = Field(default=MISSING, description="Optional editorial Markdown overview.")
    topics: Unique[LocalId]


class TaxonomyTopic(SourceModel):
    nodes: list[TaxonomyNode] = Field(min_length=1)
