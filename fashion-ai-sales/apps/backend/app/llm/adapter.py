from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional, Protocol

import httpx

from app.config import AppSettings, TierConfig
from app.llm.types import LLMMessage, LLMResponse, StopReason, ToolCall, ToolSpec, Usage


class LLMError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


class LLMClient(Protocol):
    def complete(
        self,
        system_prompt: str,
        messages: List[LLMMessage],
        tools: Optional[List[ToolSpec]] = None,
        temperature: float = 0.2,
        max_tokens: int = 1200,
        tool_choice: Optional[str] = None,
    ) -> LLMResponse:
        ...


def _map_openai_tool_choice(tool_choice: Optional[str]) -> Any:
    if not tool_choice or tool_choice == "auto":
        return "auto"
    if tool_choice == "any":
        return "required"
    if tool_choice == "none":
        return "none"
    return {"type": "function", "function": {"name": tool_choice}}


def _map_anthropic_tool_choice(tool_choice: Optional[str]) -> Dict[str, Any]:
    if not tool_choice or tool_choice == "auto":
        return {"type": "auto"}
    if tool_choice == "any":
        return {"type": "any"}
    if tool_choice == "none":
        return {"type": "none"}
    return {"type": "tool", "name": tool_choice}


def _safe_json_loads(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if not raw or not isinstance(raw, str):
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except json.JSONDecodeError:
        return {"_raw": raw}


def _openai_chat_url(base_url: str) -> str:
    clean = base_url.rstrip("/")
    if clean.endswith("/chat/completions"):
        return clean
    if clean.endswith("/v1"):
        return f"{clean}/chat/completions"
    return f"{clean}/v1/chat/completions"


def _anthropic_messages_url(base_url: str) -> str:
    clean = base_url.rstrip("/")
    if clean.endswith("/messages"):
        return clean
    if clean.endswith("/v1"):
        return f"{clean}/messages"
    return f"{clean}/v1/messages"


class OpenAICompatibleAdapter:
    def __init__(self, config: TierConfig, http_client: Optional[httpx.Client] = None) -> None:
        self.config = config
        self._http = http_client

    def complete(
        self,
        system_prompt: str,
        messages: List[LLMMessage],
        tools: Optional[List[ToolSpec]] = None,
        temperature: float = 0.2,
        max_tokens: int = 1200,
        tool_choice: Optional[str] = None,
    ) -> LLMResponse:
        if not self.config.api_key:
            raise LLMError("MISSING_API_KEY", f"Thiếu API key cho tier '{self.config.tier}'.")

        wire_messages: List[Dict[str, Any]] = []
        if system_prompt.strip():
            wire_messages.append({"role": "system", "content": system_prompt})

        for msg in messages:
            if msg.role == "user":
                wire_messages.append({"role": "user", "content": msg.content})
            elif msg.role == "assistant":
                item: Dict[str, Any] = {"role": "assistant", "content": msg.content or None}
                if msg.tool_calls:
                    item["tool_calls"] = [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                            },
                        }
                        for tc in msg.tool_calls
                    ]
                wire_messages.append(item)
            elif msg.role == "tool":
                wire_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": msg.tool_call_id or "",
                        "content": msg.content,
                    }
                )

        payload: Dict[str, Any] = {
            "model": self.config.model,
            "messages": wire_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                }
                for t in tools
            ]
            payload["tool_choice"] = _map_openai_tool_choice(tool_choice)

        url = _openai_chat_url(self.config.base_url)
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        data = _post_json(url, headers, payload, self.config.timeout_seconds, self._http)

        choices = data.get("choices") or []
        if not choices:
            raise LLMError("EMPTY_RESPONSE", f"Model '{self.config.model}' trả về phản hồi rỗng.")

        choice = choices[0]
        message = choice.get("message") or {}
        raw_reason = str(choice.get("finish_reason") or "stop")
        raw_tool_calls = message.get("tool_calls") or []

        tool_calls: List[ToolCall] = []
        for idx, tc in enumerate(raw_tool_calls):
            fn = tc.get("function") or {}
            tool_calls.append(
                ToolCall(
                    id=str(tc.get("id") or f"call_{idx}"),
                    name=str(fn.get("name") or ""),
                    arguments=_safe_json_loads(fn.get("arguments")),
                )
            )

        stop_reason: StopReason
        if tool_calls or raw_reason == "tool_calls":
            stop_reason = "tool_use"
        elif raw_reason == "length":
            stop_reason = "max_tokens"
        else:
            stop_reason = "end_turn"

        usage_raw = data.get("usage") or {}
        usage = Usage(
            prompt_tokens=int(usage_raw.get("prompt_tokens") or 0),
            completion_tokens=int(usage_raw.get("completion_tokens") or 0),
        )
        content = message.get("content") or ""
        if isinstance(content, list):
            content = "\n".join(str(p.get("text", "")) for p in content if isinstance(p, dict))

        return LLMResponse(
            stop_reason=stop_reason,
            content=str(content),
            tool_calls=tool_calls,
            usage=usage,
            model=str(data.get("model") or self.config.model),
            provider=self.config.provider,
            raw_stop_reason=raw_reason,
        )


class AnthropicAdapter:
    def __init__(
        self,
        config: TierConfig,
        http_client: Optional[httpx.Client] = None,
        enable_prompt_cache: bool = True,
    ) -> None:
        self.config = config
        self._http = http_client
        self.enable_prompt_cache = enable_prompt_cache

    def complete(
        self,
        system_prompt: str,
        messages: List[LLMMessage],
        tools: Optional[List[ToolSpec]] = None,
        temperature: float = 0.2,
        max_tokens: int = 1200,
        tool_choice: Optional[str] = None,
    ) -> LLMResponse:
        if not self.config.api_key:
            raise LLMError("MISSING_API_KEY", f"Thiếu API key cho tier '{self.config.tier}'.")

        wire_messages: List[Dict[str, Any]] = []
        for msg in messages:
            if msg.role == "user":
                wire_messages.append({"role": "user", "content": msg.content})
            elif msg.role == "assistant":
                blocks: List[Dict[str, Any]] = []
                if msg.content:
                    blocks.append({"type": "text", "text": msg.content})
                for tc in msg.tool_calls:
                    blocks.append(
                        {
                            "type": "tool_use",
                            "id": tc.id,
                            "name": tc.name,
                            "input": tc.arguments,
                        }
                    )
                wire_messages.append({"role": "assistant", "content": blocks or msg.content})
            elif msg.role == "tool":
                tool_block = {
                    "type": "tool_result",
                    "tool_use_id": msg.tool_call_id or "",
                    "content": msg.content,
                }
                # Merge consecutive tool results into a single user message per Anthropic spec
                if wire_messages and wire_messages[-1]["role"] == "user" and isinstance(wire_messages[-1]["content"], list):
                    wire_messages[-1]["content"].append(tool_block)
                else:
                    wire_messages.append({"role": "user", "content": [tool_block]})

        system_payload: Any = system_prompt
        if self.enable_prompt_cache and system_prompt.strip():
            system_payload = [
                {
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }
            ]

        payload: Dict[str, Any] = {
            "model": self.config.model,
            "system": system_payload,
            "messages": wire_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if tools:
            payload["tools"] = [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.parameters,
                }
                for t in tools
            ]
            payload["tool_choice"] = _map_anthropic_tool_choice(tool_choice)

        url = _anthropic_messages_url(self.config.base_url)
        headers = {
            "x-api-key": self.config.api_key,
            "Authorization": f"Bearer {self.config.api_key}",
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }

        data = _post_json(url, headers, payload, self.config.timeout_seconds, self._http)
        blocks = data.get("content") or []
        text_parts: List[str] = []
        tool_calls: List[ToolCall] = []

        for idx, block in enumerate(blocks):
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "text":
                text_parts.append(str(block.get("text") or ""))
            elif btype == "tool_use":
                tool_calls.append(
                    ToolCall(
                        id=str(block.get("id") or f"toolu_{idx}"),
                        name=str(block.get("name") or ""),
                        arguments=_safe_json_loads(block.get("input")),
                    )
                )

        raw_reason = str(data.get("stop_reason") or "end_turn")
        stop_reason: StopReason
        if tool_calls or raw_reason == "tool_use":
            stop_reason = "tool_use"
        elif raw_reason == "max_tokens":
            stop_reason = "max_tokens"
        else:
            stop_reason = "end_turn"

        usage_raw = data.get("usage") or {}
        usage = Usage(
            prompt_tokens=int(usage_raw.get("input_tokens") or 0),
            completion_tokens=int(usage_raw.get("output_tokens") or 0),
        )

        return LLMResponse(
            stop_reason=stop_reason,
            content="\n".join(p for p in text_parts if p).strip(),
            tool_calls=tool_calls,
            usage=usage,
            model=str(data.get("model") or self.config.model),
            provider=self.config.provider,
            raw_stop_reason=raw_reason,
        )


def _parse_json_body(raw_text: str) -> Dict[str, Any]:
    """Parse JSON response, tolerating proxies that append trailing SSE markers like `data: [DONE]`."""
    cleaned = raw_text.strip()
    if cleaned.startswith("data:"):
        cleaned = cleaned[5:].strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    decoder = json.JSONDecoder(strict=False)
    obj, _ = decoder.raw_decode(cleaned)
    if not isinstance(obj, dict):
        raise ValueError("JSON root must be an object")
    return obj


def _post_json(
    url: str,
    headers: Dict[str, str],
    payload: Dict[str, Any],
    timeout_seconds: float,
    http_client: Optional[httpx.Client] = None,
    max_retries: int = 2,
    backoff_seconds: float = 0.5,
) -> Dict[str, Any]:
    last_error: Optional[LLMError] = None
    for attempt in range(max_retries + 1):
        try:
            if http_client is not None:
                resp = http_client.post(url, headers=headers, json=payload, timeout=timeout_seconds)
            else:
                with httpx.Client(timeout=timeout_seconds) as client:
                    resp = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            last_error = LLMError("LLM_TIMEOUT", f"Quá thời gian chờ phản hồi từ {url}.", retryable=True)
            if attempt < max_retries:
                time.sleep(backoff_seconds * (2 ** attempt))
                continue
            raise last_error from exc
        except httpx.RequestError as exc:
            last_error = LLMError("LLM_NETWORK_ERROR", f"Lỗi kết nối LLM: {exc}", retryable=True)
            if attempt < max_retries:
                time.sleep(backoff_seconds * (2 ** attempt))
                continue
            raise last_error from exc

        if resp.status_code == 429:
            last_error = LLMError("LLM_RATE_LIMIT", f"Vượt giới hạn gọi API (429): {resp.text[:240]}", retryable=True)
            if attempt < max_retries:
                time.sleep(backoff_seconds * (2 ** attempt))
                continue
            raise last_error
        if resp.status_code >= 500:
            last_error = LLMError("LLM_SERVER_ERROR", f"Lỗi máy chủ LLM ({resp.status_code}): {resp.text[:240]}", retryable=True)
            if attempt < max_retries:
                time.sleep(backoff_seconds * (2 ** attempt))
                continue
            raise last_error
        if resp.status_code >= 400:
            # Non-retryable client error (4xx except 429)
            raise LLMError("LLM_CLIENT_ERROR", f"Lỗi request LLM ({resp.status_code}): {resp.text[:240]}", retryable=False)

        try:
            return _parse_json_body(resp.text)
        except ValueError as exc:
            raise LLMError("LLM_BAD_JSON", f"LLM trả về dữ liệu không phải JSON ({exc}): {resp.text[:200]}") from exc

    assert last_error is not None
    raise last_error


class TieredLLMRouter:
    """Routes each agent to its configured fast/balanced LLM adapter."""

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self._adapters: Dict[str, LLMClient] = {
            "fast": self._build_adapter(settings.fast),
            "balanced": self._build_adapter(settings.balanced),
        }

    @staticmethod
    def _build_adapter(cfg: TierConfig) -> LLMClient:
        if cfg.provider == "anthropic":
            return AnthropicAdapter(cfg)
        return OpenAICompatibleAdapter(cfg)

    def get_for_agent(self, agent_name: str, fallback_tier: str = "fast") -> LLMClient:
        tier_cfg = self.settings.tier_for_agent(agent_name, fallback=fallback_tier)
        return self._adapters[tier_cfg.tier]

    def get_tier(self, tier: str) -> LLMClient:
        return self._adapters["balanced" if tier == "balanced" else "fast"]
