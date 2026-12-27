"""Exercise the real agent and exporter with in-memory traffic only."""

import asyncio
import json

import httpx
import logfire
import openai
import pytest
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai.models.test import TestModel as OfflineModel

from cwm import automation
from cwm.agents import llm
from cwm.maintenance import screen
from cwm.maintenance.models import Work


@pytest.mark.parametrize("content", [True, False])
def test_conversation(monkeypatch, content):
    exporter = InMemorySpanExporter()
    telemetry = logfire.configure(
        local=True,
        send_to_logfire=False,
        console=False,
        metrics=False,
        additional_span_processors=[SimpleSpanProcessor(exporter)],
    )
    monkeypatch.setattr(llm, "_logfire", lambda: telemetry)
    monkeypatch.setenv("LOGFIRE_TOKEN", "offline")
    monkeypatch.setenv("GITHUB_RUN_ID", "8123456789")
    config = automation.settings().logfire.model_copy(update={"include_content": content})
    settings = automation.settings().model_copy(update={"logfire": config})
    monkeypatch.setattr(automation, "settings", lambda: settings)
    agent = llm.make_agent(OfflineModel(), name="review")
    asyncio.run(agent.run("example-input-123"))
    spans = exporter.get_finished_spans()
    assert any("8123456789" in str(s.attributes) for s in spans)
    assert any("gen_ai.conversation.id" in s.attributes for s in spans)
    assert any("gen_ai.usage.input_tokens" in s.attributes for s in spans)
    assert any("example-input-123" in str(s.attributes) for s in spans) == content


@pytest.mark.parametrize("status", ["completed", "incomplete", "refusal", "failed"])
def test_screening_transport(monkeypatch, status):
    monkeypatch.delenv("LOGFIRE_TOKEN", raising=False)
    monkeypatch.setenv("LLM_API_KEY", "offline")
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        assert not body["store"] and not body.get("tools")
        assert body["max_output_tokens"] == 1088 and body["reasoning"]["effort"] == "low"
        assert body["text"]["format"]["strict"]
        text = '{"items":[{"id":"a","decision":"core"}]}' if status == "completed" else "{"
        content = {"type": "output_text", "text": text, "annotations": []}
        if status == "refusal":
            content = {"type": "refusal", "refusal": "declined"}
        return httpx.Response(
            200,
            json={
                "id": "resp_1",
                "object": "response",
                "created_at": 1,
                "model": body["model"],
                "status": "completed" if status == "refusal" else status,
                "output": [{"type": "message", "id": "msg_1", "role": "assistant", "content": [content]}],
                "usage": {
                    "input_tokens": 100,
                    "input_tokens_details": {"cached_tokens": 60},
                    "output_tokens": 10,
                    "total_tokens": 110,
                },
            },
        )

    client = openai.AsyncOpenAI(
        api_key="offline", http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond))
    )
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kwargs: client)
    from cwm.agents.usage import collect_usage

    with collect_usage() as rows:
        body = screen.request(automation.settings(), [Work(id="a", source={})])
        if status in ("refusal", "failed"):
            with pytest.raises(llm.ProviderError):
                llm.classify(**body)
        else:
            output = llm.classify(**body)
            assert (output is not None) == (status == "completed")
    assert client.is_closed() and len(requests) == 1
    assert rows[0]["input_tokens"] == 100 and rows[0]["cache_read_tokens"] == 60
    assert rows[0]["output_tokens"] == 10


@pytest.mark.parametrize("enabled,token", [(False, "offline"), (True, "")])
def test_telemetry_requires_config_and_token(monkeypatch, enabled, token):
    monkeypatch.setenv("LOGFIRE_TOKEN", token)
    monkeypatch.setattr(llm, "_logfire", lambda: pytest.fail("Unexpected telemetry"))
    config = automation.settings().logfire.model_copy(update={"enabled": enabled})
    settings = automation.settings().model_copy(update={"logfire": config})
    monkeypatch.setattr(automation, "settings", lambda: settings)
    llm.make_agent(OfflineModel(), name="review")


def test_screening_http_error_is_sanitized(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "offline")

    def respond(request):
        return httpx.Response(429, json={"error": {"message": "sensitive response"}})

    client = openai.AsyncOpenAI(
        api_key="offline",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
    )
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kwargs: client)
    with pytest.raises(llm.ProviderError, match="^HTTP 429$"):
        llm.classify(**screen.request(automation.settings(), [Work(id="a", source={})]))
    assert client.is_closed()
