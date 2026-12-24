"""Controlled terms for training data."""

from typing import Annotated, Literal

from pydantic import Field

type DatasetAccess = Annotated[
    Literal["public", "private", "gated", "restricted", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "dataset_access"}),
]

type DatasetPurpose = Annotated[
    Literal[
        "training", "validation", "evaluation", "demonstration", "unknown", "not_reported", "not_applicable"
    ],
    Field(json_schema_extra={"vocabulary": "dataset_purpose"}),
]

type Modality = Annotated[
    Literal[
        "rgb",
        "video",
        "image",
        "depth",
        "normals",
        "flow",
        "segmentation",
        "material",
        "geometry",
        "pose",
        "trajectory",
        "action",
        "camera",
        "code",
        "state",
        "text",
        "audio",
        "unknown",
        "not_reported",
        "not_applicable",
    ],
    Field(json_schema_extra={"vocabulary": "modality"}),
]

type ScaleUnit = Annotated[
    Literal[
        "hours",
        "clips",
        "videos",
        "frames",
        "images",
        "samples",
        "scenes",
        "trajectories",
        "pairs",
        "programs",
        "tokens",
        "environments",
        "episodes",
        "events",
        "tasks",
    ],
    Field(json_schema_extra={"vocabulary": "scale_unit"}),
]

type TrainingMethod = Annotated[
    Literal[
        "distillation",
        "step_distillation",
        "supervised_learning",
        "reinforcement_learning",
        "imitation_learning",
        "self_supervised_learning",
        "unknown",
        "not_reported",
        "not_applicable",
        "sft",
        "dpo",
    ],
    Field(json_schema_extra={"vocabulary": "training_method"}),
]

type TrainingKind = Annotated[
    Literal["pretraining", "post_training", "finetuning", "adaptation", "unknown", "not_reported"],
    Field(json_schema_extra={"vocabulary": "training_kind"}),
]

type ParameterUpdate = Annotated[
    Literal["full", "lora", "adapter", "frozen", "unknown", "not_reported", "not_applicable", "partial"],
    Field(json_schema_extra={"vocabulary": "parameter_update"}),
]

type RatioBasis = Annotated[
    Literal["samples", "tokens", "steps", "sampling_probability"],
    Field(json_schema_extra={"vocabulary": "ratio_basis"}),
]

type DataDisclosure = Annotated[
    Literal["complete", "partial", "unknown", "not_reported"],
    Field(json_schema_extra={"vocabulary": "data_disclosure"}),
]

type TrainingStatus = Annotated[
    Literal["trained", "training_free", "unknown", "not_reported", "not_applicable"],
    Field(json_schema_extra={"vocabulary": "training_status"}),
]

TERMS = {
    "dataset_access": {
        "values": {
            "public": "Public",
            "private": "Private",
            "gated": "Gated",
            "restricted": "Restricted",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "public": "The stated dataset edition or subset is available without a gated download.",
            "private": "The source explicitly states that the dataset is private or unavailable publicly.",
            "gated": "Access requires registration or an access request before downloading.",
            "restricted": "Availability is limited to a specified audience or condition.",
        },
        "excludes": {
            "public": [
                "An evaluation-only release of an otherwise private training corpus.",
                "A public landing page, file manifest or open license without evidence of access to the named material.",
                "A released edition whose relationship to the actual training dataset is undetermined.",
            ],
        },
    },
    "dataset_purpose": {
        "values": {
            "training": "Training",
            "validation": "Validation",
            "evaluation": "Evaluation",
            "demonstration": "Demonstration",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "training": "The documented dataset or subset supplies training inputs or targets.",
            "validation": "The dataset is used for validation or model selection.",
            "evaluation": "The dataset is used to measure performance.",
            "demonstration": "The dataset supplies examples or demonstration artifacts.",
        },
    },
    "modality": {
        "values": {
            "rgb": "RGB",
            "video": "Video",
            "image": "Image",
            "depth": "Depth",
            "normals": "Surface normals",
            "flow": "Optical flow",
            "segmentation": "Segmentation",
            "material": "Material buffers",
            "geometry": "Geometry",
            "pose": "Pose",
            "trajectory": "Trajectory",
            "action": "Action",
            "camera": "Camera parameters",
            "code": "Code",
            "state": "World state",
            "text": "Text",
            "audio": "Audio",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        }
    },
    "scale_unit": {
        "values": {
            "hours": "Hours",
            "clips": "Clips",
            "videos": "Videos",
            "frames": "Frames",
            "images": "Images",
            "samples": "Samples",
            "scenes": "Scenes",
            "trajectories": "Trajectories",
            "pairs": "Pairs",
            "programs": "Programs",
            "tokens": "Tokens",
            "environments": "Environments",
            "episodes": "Episodes",
            "events": "Events",
            "tasks": "Tasks",
        },
        "definitions": {
            "programs": "Count executable programs independently of their paired inputs or conditions.",
            "pairs": "Count paired examples. Identify both elements in scope, such as a program and a condition.",
        },
    },
    "scale_qualifier": {
        "values": {
            "exact": "Exact",
            "approximate": "Approximate",
            "at_least": "Lower bound",
            "at_most": "Upper bound",
            "range": "Range",
        },
        "definitions": {
            "exact": "An exact reported quantity in the stated unit and scope.",
            "approximate": "A reported estimated or rounded quantity.",
            "at_least": "A reported lower bound.",
            "at_most": "A reported upper bound.",
            "range": "Reported lower and upper bounds for the same measure.",
        },
    },
    "training_method": {
        "values": {
            "distillation": "Distillation",
            "step_distillation": "Step distillation",
            "supervised_learning": "Supervised learning",
            "reinforcement_learning": "Reinforcement learning",
            "imitation_learning": "Imitation learning",
            "self_supervised_learning": "Self-supervised learning",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
            "sft": "Supervised fine-tuning (SFT)",
            "dpo": "Direct preference optimization (DPO)",
        },
        "parents": {"step_distillation": "distillation", "sft": "supervised_learning"},
        "definitions": {
            "distillation": "Learns from a teacher model or its outputs.",
            "step_distillation": "Distills a multi-step generation "
            "process into fewer prediction or "
            "sampling steps.",
            "supervised_learning": "Fits model predictions to provided labels or targets.",
            "sft": "Supervised adaptation of a pretrained model on task examples.",
            "reinforcement_learning": "Optimizes behavior using reward or "
            "return signals through an RL "
            "procedure.",
            "imitation_learning": "Learns a policy from demonstrations or expert actions.",
            "self_supervised_learning": "Uses targets derived from the input data itself.",
            "dpo": "Optimizes preference pairs using direct preference optimization.",
        },
        "excludes": {
            "step_distillation": ["Few inference steps without documented distillation."],
            "reinforcement_learning": ["Feedback at inference without RL training."],
        },
    },
    "training_kind": {
        "values": {
            "pretraining": "Pretraining",
            "post_training": "Post-training",
            "finetuning": "Fine-tuning",
            "adaptation": "Adaptation",
            "unknown": "Unknown",
            "not_reported": "Not reported",
        },
        "definitions": {
            "pretraining": "Initial large-scale model training.",
            "post_training": "Training after initial pretraining.",
            "finetuning": "Adapts pretrained parameters on task or domain examples.",
            "adaptation": "Adapts an existing model to a documented context.",
        },
    },
    "parameter_update": {
        "values": {
            "full": "Full parameter update",
            "lora": "LoRA",
            "adapter": "Adapter",
            "frozen": "Frozen",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
            "partial": "Partial parameter update",
        },
        "definitions": {
            "full": "Updates all parameters of the specified model during the stage.",
            "lora": "Updates low-rank adaptation parameters.",
            "adapter": "Trains adapter components attached to a base model.",
            "partial": "Updates only a documented subset of model parameters.",
            "frozen": "The specified model has no parameter updates during this stage.",
        },
        "excludes": {
            "frozen": ["Frozen backbone with trainable adapters when recording the entire adapted model."]
        },
    },
    "ratio_basis": {
        "values": {
            "samples": "Samples",
            "tokens": "Tokens",
            "steps": "Training steps",
            "sampling_probability": "Sampling probability",
        },
        "definitions": {
            "samples": "Share of dataset examples counted across the specified mixture.",
            "tokens": "Share of training tokens in the specified mixture.",
            "steps": "Share of optimizer or training steps allocated to the specified input.",
            "sampling_probability": "Declared probability of selecting a dataset input at a documented sampling event.",
        },
        "excludes": {
            "samples": ["A probability of dropping an input condition or switching history modes."],
            "sampling_probability": [
                "A ratio of generated versus ground-truth history conditioning that does not sample dataset sources."
            ],
        },
    },
    "data_disclosure": {
        "values": {
            "complete": "Complete",
            "partial": "Partial",
            "unknown": "Unknown",
            "not_reported": "Not reported",
        },
        "definitions": {
            "complete": "The source establishes that all data sources used in this stage are specified.",
            "partial": "Some data sources are specified while others are "
            "explicitly undisclosed or unaccounted for.",
        },
    },
    "training_status": {
        "values": {
            "trained": "Trained",
            "training_free": "Training-free",
            "unknown": "Unknown",
            "not_reported": "Not reported",
            "not_applicable": "Not applicable",
        },
        "definitions": {
            "trained": "The work performs training on a learned component.",
            "training_free": "The source establishes that the method uses no task-specific training.",
        },
        "excludes": {
            "training_free": [
                "Missing training information or use of a pretrained model without examining modifications."
            ]
        },
    },
}
