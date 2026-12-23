"""Controlled terms for architecture."""

from typing import Annotated, Literal

from pydantic import Field

type ModelRole = Annotated[
    Literal[
        "renderer",
        "teacher",
        "student",
        "world_model",
        "decoder",
        "encoder",
        "policy",
        "critic",
        "base_model",
        "unknown",
        "not_reported",
        "not_applicable",
        "planner",
        "generator",
    ],
    Field(json_schema_extra={"vocabulary": "model_role"}),
]

type VideoParadigm = Annotated[
    Literal["diffusion", "autoregressive", "flow_matching"],
    Field(json_schema_extra={"vocabulary": "video_paradigm"}),
]

TERMS = {
    "model_role": {
        "values": {
            "renderer": "Renderer",
            "teacher": "Teacher",
            "student": "Student",
            "world_model": "World model",
            "decoder": "Decoder",
            "encoder": "Encoder",
            "policy": "Policy",
            "critic": "Critic",
            "base_model": "Base model",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
            "planner": "Planner",
            "generator": "Generator",
        },
        "definitions": {
            "renderer": "Generates observations from state, proxies or other conditioning signals.",
            "teacher": "Provides learned targets, predictions or guidance to another trained model.",
            "student": "Learns from another model's targets, guidance or distribution.",
            "world_model": "Models environment state evolution or predicts action-conditioned outcomes.",
            "decoder": "Transforms encoded representations into observations or outputs.",
            "encoder": "Transforms inputs into representations used by other components.",
            "policy": "Selects actions from available observations or state.",
            "critic": "Evaluates candidate actions, outputs or learned values.",
            "base_model": "Provides the pretrained starting model for a documented adaptation.",
            "planner": "Constructs action sequences, programs or plans using problem context.",
            "generator": "Produces artifacts or signals as a documented generative component.",
        },
        "excludes": {
            "world_model": ["A neural renderer with no state-transition function."],
            "base_model": ["An unrelated baseline or API dependency."],
        },
    },
    "video_paradigm": {
        "values": {
            "diffusion": "Diffusion",
            "autoregressive": "Autoregressive",
            "flow_matching": "Flow matching",
        },
        "definitions": {
            "diffusion": "Samples by reversing a learned diffusion or denoising process.",
            "autoregressive": "Predicts successive outputs conditioned on previous outputs.",
            "flow_matching": "Learns a vector field transporting samples between distributions.",
        },
    },
}
