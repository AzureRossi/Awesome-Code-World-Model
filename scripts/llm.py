"""Optional OpenAI-compatible clients for independent intake and review."""

import os


def get_model():
    api_key, base_url, model_name = (os.getenv(name) for name in ('LLM_API_KEY','LLM_BASE_URL','LLM_MODEL'))
    if not api_key or not base_url or not model_name:
        return None
    from source_tools import source_url
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    source_url(base_url)
    return OpenAIChatModel(model_name, provider=OpenAIProvider(base_url=base_url, api_key=api_key))


def create_review_model(base_url, api_key, model_name, timeout):
    """A fresh review client, independent of the intake provider and history."""
    from openai import AsyncOpenAI
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    client = AsyncOpenAI(base_url=base_url, api_key=api_key, timeout=timeout, max_retries=0)
    return OpenAIChatModel(model_name, provider=OpenAIProvider(openai_client=client)), client
