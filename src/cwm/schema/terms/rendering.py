"""Controlled terms for rendering."""

from typing import Annotated, Literal

from pydantic import Field

type ConditionSignal = Annotated[
    Literal[
        "depth",
        "rgb",
        "normals",
        "flow",
        "segmentation",
        "material",
        "proxy_video",
        "camera",
        "text",
        "geometry",
        "pose",
        "trajectory",
        "action",
        "latent",
        "state",
        "reference_image",
        "unknown",
        "not_reported",
        "not_applicable",
    ],
    Field(json_schema_extra={"vocabulary": "condition_signal"}),
]

type ConditionRole = Annotated[
    Literal[
        "input",
        "target",
        "supervision",
        "evaluation",
        "construction",
        "unknown",
        "not_reported",
        "not_applicable",
    ],
    Field(json_schema_extra={"vocabulary": "condition_role"}),
]

type ConditionStage = Annotated[
    Literal["training", "inference", "evaluation", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "condition_stage"}),
]

type Delivery = Annotated[
    Literal[
        "streaming",
        "streaming_generation",
        "streaming_decoding",
        "streaming_transport",
        "world_expansion",
        "unknown",
        "not_reported",
        "not_applicable",
    ],
    Field(json_schema_extra={"vocabulary": "delivery"}),
]

type ProxySource = Annotated[
    Literal["engine", "program", "human", "sensor", "model", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "proxy_source"}),
]

type ProxyRendering = Annotated[
    Literal["rasterization", "ray_tracing", "simulation", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "proxy_rendering"}),
]

type ConditionTiming = Annotated[
    Literal["precomputed", "online", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "condition_timing"}),
]

type InjectionMethod = Annotated[
    Literal[
        "concatenation",
        "feature_fusion",
        "cross_attention",
        "control_branch",
        "context_reference",
        "unknown",
        "not_reported",
    ],
    Field(json_schema_extra={"vocabulary": "injection_method"}),
]

TERMS = {
    "condition_signal": {
        "values": {
            "depth": "Depth",
            "rgb": "RGB",
            "normals": "Surface normals",
            "flow": "Optical flow",
            "segmentation": "Segmentation",
            "material": "Material buffers",
            "proxy_video": "Proxy video",
            "camera": "Camera parameters",
            "text": "Text",
            "geometry": "Geometry",
            "pose": "Pose",
            "trajectory": "Trajectory",
            "action": "Action",
            "latent": "Latent",
            "state": "Explicit state",
            "reference_image": "Reference image",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "aliases": {"optical_flow": "flow"},
        "definitions": {
            "depth": "Per-pixel scene distance or a depth map.",
            "rgb": "Color observations or frames.",
            "normals": "Surface orientation maps.",
            "flow": "Optical flow or projected image motion.",
            "segmentation": "Masks or region/object labels.",
            "material": "Rendered material attributes or material buffers.",
            "proxy_video": "A preliminary video used to guide another "
            "component, possibly containing several "
            "rendered channels.",
            "camera": "Camera intrinsics, extrinsics or camera motion parameters.",
            "text": "Textual descriptions or instructions.",
            "geometry": "Geometric scene representations or direct geometry features.",
            "pose": "Object, body or joint pose parameters.",
            "trajectory": "A sequence of positions, transforms or states.",
            "action": "A control or action signal.",
            "latent": "A learned encoded representation used as condition.",
            "state": "Inspectable operative state variables or records supplied as input.",
            "reference_image": "An image supplied to anchor appearance or content.",
        },
        "excludes": {"proxy_video": ["A final generated video that is never used as a condition."]},
    },
    "condition_role": {
        "values": {
            "input": "Model input",
            "target": "Generation target",
            "supervision": "Supervision",
            "evaluation": "Evaluation",
            "construction": "Construction",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "input": "A condition consumed by the documented target model during prediction.",
            "target": "A signal the target model is tasked to produce.",
            "supervision": "A condition used as a learning target, loss or training guidance.",
            "evaluation": "A condition used for an evaluation or controlled test.",
            "construction": "A signal used to construct upstream artifacts or environment specifications.",
        },
    },
    "condition_stage": {
        "values": {
            "training": "Training",
            "inference": "Inference",
            "evaluation": "Evaluation",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "training": "The relation is exercised during parameter learning, including recorded inputs or generated training rollouts.",
            "inference": "The relation is exercised when the target component generates, predicts or acts without a parameter update.",
            "evaluation": "The relation is specifically exercised in an evaluation configuration; distinguish signal production and consumption.",
        },
        "examples": {
            "training": [
                "Recorded depth used for supervised rendering; it need not be available during inference."
            ],
            "inference": ["Online depth projected from a learned rollout for the renderer."],
        },
    },
    "delivery": {
        "values": {
            "streaming": "Streaming delivery",
            "streaming_generation": "Streaming generation",
            "streaming_decoding": "Streaming decoding",
            "streaming_transport": "Streaming transport",
            "world_expansion": "On-demand world expansion",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "parents": {
            "streaming_generation": "streaming",
            "streaming_decoding": "streaming",
            "streaming_transport": "streaming",
        },
        "definitions": {
            "streaming": "Incremental output delivery is established; the exact "
            "incremental stage may be unspecified.",
            "streaming_generation": "The model incrementally generates successive portions of the result.",
            "streaming_decoding": "A decoder incrementally realizes generated latent or encoded output.",
            "streaming_transport": "A transport pipeline incrementally sends output to the consumer.",
            "world_expansion": "New world content is created on demand as the "
            "interaction explores beyond existing content.",
        },
        "excludes": {
            "streaming_transport": ["Video playback rate alone."],
            "world_expansion": ["Streaming a pre-existing video or scene."],
        },
    },
    "proxy_source": {
        "values": {
            "engine": "Engine rendering",
            "program": "Program synthesis",
            "human": "Human authored",
            "sensor": "Sensor-derived",
            "model": "Model-generated",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "engine": "An execution or rendering engine produces the proxy.",
            "program": "A program computes or synthesizes a proxy signal.",
            "human": "A human provides or constructs the proxy artifact.",
            "sensor": "Captured or processed sensor information supplies the proxy.",
            "model": "A learned model generates the proxy artifact.",
        },
    },
    "proxy_rendering": {
        "values": {
            "rasterization": "Rasterization",
            "ray_tracing": "Ray tracing",
            "simulation": "Simulation",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "rasterization": "Projects scene primitives through a rasterization pipeline.",
            "ray_tracing": "Produces observations by tracing rays through scene geometry.",
            "simulation": "Computes proxy signals through simulation or physical evolution.",
        },
    },
    "condition_timing": {
        "values": {
            "precomputed": "Precomputed",
            "online": "Online",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "precomputed": "The signal is computed before the generation or execution run that consumes it.",
            "online": "The signal is generated during the consuming run, potentially as state advances.",
        },
        "examples": {
            "precomputed": ["A full depth sequence is rendered before a video generation call."],
            "online": [
                "A simulator advances under live actions and renders each new depth map for the consuming model."
            ],
        },
        "excludes": {
            "online": [
                "Sequentially reading frames from a precomputed video.",
                "A training corpus produced by a simulator before the consuming model runs.",
            ],
        },
    },
    "injection_method": {
        "values": {
            "concatenation": "Concatenation",
            "feature_fusion": "Feature fusion",
            "cross_attention": "Cross-attention",
            "control_branch": "Control branch",
            "context_reference": "Context reference",
            "unknown": "Unknown",
            "not_reported": "Not reported",
        },
        "definitions": {
            "concatenation": "Additional conditioning channels or tokens "
            "are concatenated with model inputs or "
            "features.",
            "feature_fusion": "Projected or encoded conditioning "
            "features are combined with internal model "
            "features.",
            "cross_attention": "Model queries attend to keys and values "
            "derived from the conditioning signal.",
            "control_branch": "A dedicated conditioning network produces "
            "signals injected into the target network.",
            "context_reference": "Reference observations are provided "
            "through the model's existing temporal "
            "or multimodal context.",
        },
        "excludes": {"control_branch": ["LoRA or distillation by itself."]},
    },
}
