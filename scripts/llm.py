"""Optional OpenAI-compatible model for the issue fact checker."""

import os


def get_model():
    api_key = os.getenv('LLM_API_KEY')
    if not api_key:
        return None
    from pydantic_ai.models.openai import OpenAIModel
    from pydantic_ai.providers.openai import OpenAIProvider

    return OpenAIModel(
        os.getenv('LLM_MODEL') or 'deepseek-chat',
        provider=OpenAIProvider(
            base_url=os.getenv('LLM_BASE_URL') or 'https://api.deepseek.com/v1',
            api_key=api_key,
        ),
    )
