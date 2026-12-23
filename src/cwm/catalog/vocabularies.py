"""Machine vocabulary projection from the controlled Python term modules."""

from copy import deepcopy

from cwm.schema.terms import (
    architecture,
    classification,
    evaluation,
    program,
    rendering,
    reported,
    resources,
    training_data,
    verification,
    world_modeling,
)


def vocabularies():
    """Expose labels, explanations, aliases and task groups next to schema-backed IDs."""
    return deepcopy(
        {
            "vocabularies": {
                name: vocabulary
                for module in (
                    architecture,
                    classification,
                    evaluation,
                    program,
                    rendering,
                    reported,
                    resources,
                    training_data,
                    verification,
                    world_modeling,
                )
                for name, vocabulary in module.TERMS.items()
            },
            "task_groups": classification.TASK_GROUPS,
            "missing_states": verification.MISSING_STATES,
        }
    )
