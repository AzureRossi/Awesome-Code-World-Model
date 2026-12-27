"""Typed mappings for the two checkpoint tables maintained by Alembic."""

from typing import Any

from sqlalchemy import JSON, Index, Text
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class JSONText(JSON):
    """Use SQLAlchemy JSON operators and codecs on the checkpoint's existing TEXT columns."""


@compiles(JSONText, "sqlite")
def compile_json_text(type_, compiler, **kwargs):
    return "TEXT"


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}


class State(Base):
    __tablename__ = "state"

    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[Any] = mapped_column(JSONText, nullable=False)


class Work(Base):
    __tablename__ = "work"
    __table_args__ = (Index("work_fingerprint", "fingerprint"),)

    id: Mapped[str] = mapped_column(primary_key=True)
    fingerprint: Mapped[str]
    source: Mapped[dict] = mapped_column(JSONText)
    stage: Mapped[str]
    reason: Mapped[str] = mapped_column(server_default="")
    received: Mapped[str]
    result: Mapped[dict | list | None] = mapped_column(JSONText(none_as_null=True))
    pr: Mapped[str | None]
    resume_stage: Mapped[str | None]

    def move(self, stage: str, reason: str = "", result: dict | list | None = None):
        self.stage, self.reason, self.result = stage, reason, result
        if stage != "retry":
            self.resume_stage = None
