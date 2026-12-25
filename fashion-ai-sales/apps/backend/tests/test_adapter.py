from __future__ import annotations

import json

import httpx

from app.config import TierConfig
from app.llm.adapter import LLMError, OpenAICompatibleAdapter, _parse_json_body, _post_json
from app.llm.types import LLMMessage


def test_parse_json_body_tolerates_trailing_sse_done() -> None:
    raw = '{"choices":[{"message":{"content":"OK"}}]}\n\ndata: [DONE]\n\n'
    parsed = _parse_json_body(raw)
    assert parsed["choices"][0]["message"]["content"] == "OK"


def test_openai_adapter_sets_stream_false_and_handles_sse_tail() -> None:
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content.decode("utf-8")))
        body = (
            '{"choices":[{"finish_reason":"stop","message":{"content":"Chào bạn!"}}],'
            '"model":"deepseek-v4.1-flash-1214","usage":{"prompt_tokens":10,"completion_tokens":5}}'
            "\n\ndata: [DONE]\n\n"
        )
        return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    cfg = TierConfig(
        tier="fast",
        provider="openai_compatible",
        api_key="test-key",
        base_url="https://example.com/v1",
        model="deepseek-v4.1-flash-1214",
    )
    adapter = OpenAICompatibleAdapter(cfg, http_client=client)
    resp = adapter.complete("sys", [LLMMessage(role="user", content="hi")])

    assert captured["stream"] is False
    assert resp.content == "Chào bạn!"
    assert resp.usage.total_tokens == 15


def test_post_json_retries_on_5xx_and_fails_fast_on_400() -> None:
    import pytest

    attempts = {"count": 0}

    def flaky_handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(503, text="temporary outage")
        return httpx.Response(200, json={"ok": True})

    client = httpx.Client(transport=httpx.MockTransport(flaky_handler))
    res = _post_json("https://example.com/v1/chat/completions", {}, {}, 5.0, http_client=client, max_retries=2, backoff_seconds=0.0)
    assert res == {"ok": True}
    assert attempts["count"] == 2

    bad_attempts = {"count": 0}

    def bad_handler(request: httpx.Request) -> httpx.Response:
        bad_attempts["count"] += 1
        return httpx.Response(400, text="bad request")

    client2 = httpx.Client(transport=httpx.MockTransport(bad_handler))
    with pytest.raises(LLMError) as exc:
        _post_json("https://example.com/v1/chat/completions", {}, {}, 5.0, http_client=client2, max_retries=2, backoff_seconds=0.0)
    assert exc.value.code == "LLM_CLIENT_ERROR"
    assert bad_attempts["count"] == 1


def test_tool_choice_mapping_openai_and_anthropic() -> None:
    from app.llm.adapter import AnthropicAdapter, _map_anthropic_tool_choice, _map_openai_tool_choice
    from app.llm.types import ToolSpec

    assert _map_openai_tool_choice(None) == "auto"
    assert _map_openai_tool_choice("auto") == "auto"
    assert _map_openai_tool_choice("any") == "required"
    assert _map_openai_tool_choice("none") == "none"
    assert _map_openai_tool_choice("search_catalog") == {"type": "function", "function": {"name": "search_catalog"}}

    assert _map_anthropic_tool_choice(None) == {"type": "auto"}
    assert _map_anthropic_tool_choice("auto") == {"type": "auto"}
    assert _map_anthropic_tool_choice("any") == {"type": "any"}
    assert _map_anthropic_tool_choice("none") == {"type": "none"}
    assert _map_anthropic_tool_choice("search_catalog") == {"type": "tool", "name": "search_catalog"}

    captured_anth = {}

    def anth_handler(request: httpx.Request) -> httpx.Response:
        captured_anth.update(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn", "usage": {"input_tokens": 5, "output_tokens": 2}})

    cfg = TierConfig(tier="balanced", provider="anthropic", api_key="k", base_url="https://example.com", model="claude-sonnet-5-5")
    anth = AnthropicAdapter(cfg, http_client=httpx.Client(transport=httpx.MockTransport(anth_handler)))
    anth.complete(
        "sys",
        [LLMMessage(role="user", content="hi")],
        tools=[ToolSpec(name="search_catalog", description="desc", parameters={"type": "object"})],
        tool_choice="search_catalog",
    )
    assert captured_anth["tool_choice"] == {"type": "tool", "name": "search_catalog"}
    assert isinstance(captured_anth["system"], list)
    assert captured_anth["system"][0]["cache_control"] == {"type": "ephemeral"}

