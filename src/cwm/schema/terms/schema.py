"""Validation of controlled terms and their published metadata."""

import re
from typing import Annotated

from pydantic import MISSING, Field

from cwm.schema.common import STRICT_END, SourceModel, Text

SnakeId = Annotated[str, Field(pattern=re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*" + STRICT_END))]
Labels = Annotated[dict[str, Text], Field(min_length=1)]
TermLabels = Annotated[dict[SnakeId, Text], Field(min_length=1)]


class Vocabulary(SourceModel):
    values: TermLabels
    aliases: dict[SnakeId, Text] | MISSING = MISSING
    parents: dict[SnakeId, Text] | MISSING = MISSING
    definitions: TermLabels | MISSING = MISSING
    includes: dict[SnakeId, list[Text]] | MISSING = MISSING
    excludes: dict[SnakeId, list[Text]] | MISSING = MISSING
    examples: dict[SnakeId, list[Text]] | MISSING = MISSING


class TaskGroup(SourceModel):
    id: str
    name: Text | MISSING = MISSING
    tasks: list[str]


class Vocabularies(SourceModel):
    vocabularies: dict[str, Vocabulary]
    task_groups: list[TaskGroup]
    missing_states: Labels
