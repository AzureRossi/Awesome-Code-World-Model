"""Validate trusted automation policy separately from the public catalog."""

from functools import cache
from typing import Annotated

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PositiveInt,
    field_validator,
    model_validator,
)
from ruamel.yaml import YAML, YAMLError

from cwm import ROOT
from cwm.errors import CwmError


class Config(BaseModel):
    model_config = ConfigDict(
        frozen=True, strict=True, extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )


type ModelName = Annotated[str, Field(min_length=1)]


class Tasks(Config):
    initial: ModelName
    intake: ModelName
    review: ModelName


class Logfire(Config):
    enabled: bool
    include_content: bool
    include_binary_content: bool


class Agents(Config):
    logfire: Logfire
    base_url: AnyHttpUrl
    models: dict[ModelName, ModelName]
    tasks: Tasks

    @field_validator("base_url")
    @classmethod
    def endpoint(cls, url):
        if (
            url.scheme != "https"
            or url.username is not None
            or url.password is not None
            or url.query is not None
            or url.fragment is not None
        ):
            raise ValueError("Expected a credential-free HTTPS endpoint")
        return url

    @model_validator(mode="after")
    def resolve_models(self):
        if not set(self.tasks.model_dump().values()) <= self.models.keys():
            raise ValueError("Unknown model alias")
        return self


type FrozenList[T] = Annotated[
    tuple[T, ...], BeforeValidator(lambda v: tuple(v) if isinstance(v, list) else v)
]


class Maintenance(Config):
    daily_research_limit: PositiveInt
    weekly_research_limit: PositiveInt
    daily_limit: int = Field(ge=1, le=1500)
    batch_size: int = Field(ge=1, le=40)
    categories: FrozenList[Annotated[str, Field(pattern=r"^[a-zA-Z.-]+$")]] = Field(min_length=1)
    lookback_days: int = Field(ge=1, le=365)


class Review(Config):
    submission_app: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    enabled: bool
    maintainers: FrozenList[Annotated[str, Field(pattern=r"^[A-Za-z0-9-]{1,39}$")]]
    max_papers: int = Field(ge=1, le=8)
    max_tool_calls: int = Field(ge=1, le=30)
    max_input_tokens: PositiveInt
    timeout_seconds: int = Field(ge=1, le=600)
    hourly_limit: int = Field(ge=1, le=100)


class Policy(Config):
    maintenance: Maintenance
    review: Review


def read_config(name):
    path = ROOT / "config" / f"{name}.yaml"
    try:
        return YAML(typ="safe", pure=True).load(path)
    except YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" at line {mark.line + 1}" if mark else ""
        raise CwmError(f"Invalid YAML in config/{path.name}{where}") from exc


class Settings(Policy):
    logfire: Logfire
    models: Tasks
    base_url: AnyHttpUrl


@cache
def settings():
    agents = Agents.model_validate(read_config("agents"))
    policy = Policy.model_validate(read_config("automation"))
    return Settings(
        maintenance=policy.maintenance,
        review=policy.review,
        base_url=agents.base_url,
        logfire=agents.logfire,
        models=Tasks(**{task: agents.models[alias] for task, alias in agents.tasks.model_dump().items()}),
    )
