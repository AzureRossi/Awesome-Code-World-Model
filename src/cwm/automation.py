"""Validate trusted automation policy separately from the public catalog."""

from functools import cache
from typing import Annotated

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, PositiveFloat, field_validator, model_validator

from cwm import ROOT
from cwm.catalog.yaml_source import decode_yaml, read_bytes


class Config(BaseModel):
    model_config = ConfigDict(
        strict=True, hide_input_in_errors=True, extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )


class Model(Config):
    name: str = Field(min_length=1)
    input: PositiveFloat
    output: PositiveFloat


class Tasks(Config):
    initial: str
    intake: str
    review: str


class Agents(Config):
    base_url: AnyHttpUrl
    models: dict[Annotated[str, Field(min_length=1)], Model]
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


class Budget(Config):
    target: PositiveFloat
    soft: PositiveFloat
    hard: PositiveFloat
    remote_reserve: PositiveFloat

    @model_validator(mode="after")
    def limits(self):
        if not self.target <= self.soft <= self.hard or self.remote_reserve >= self.soft:
            raise ValueError("Invalid budget limits")
        return self


class Screening(Config):
    billing_day: int = Field(ge=1, le=31)
    batch_size: int = Field(ge=1, le=40)
    budget: Budget


class Harvest(Config):
    categories: list[Annotated[str, Field(pattern=r"^[a-zA-Z.-]+$")]] = Field(min_length=1)
    lookback_days: int = Field(ge=1, le=365)


class Review(Config):
    enabled: bool
    maintainers: list[Annotated[str, Field(pattern=r"^[A-Za-z0-9-]{1,39}$")]]
    max_papers: int = Field(ge=1, le=8)
    max_tool_calls: int = Field(ge=1, le=30)
    timeout_seconds: int = Field(ge=1, le=600)
    hourly_limit: int = Field(ge=1, le=100)


class Policy(Config):
    harvest: Harvest
    screening: Screening
    review: Review


def read(name):
    return decode_yaml(read_bytes(ROOT / "config" / f"{name}.yaml"))[1]


@cache
def settings():
    policy = Policy.model_validate(read("automation")).model_dump()
    agents = Agents.model_validate(read("agents"))
    policy["screening"]["models"] = {
        k: agents.models[v].model_dump() for k, v in agents.tasks.model_dump().items()
    }
    return {**policy, "base_url": str(agents.base_url)}
