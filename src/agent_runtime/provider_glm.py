"""GLM (Zhipu BigModel) OpenAI-compatible chat provider."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Protocol

from agent_runtime.types import Message, ModelResponse


DEFAULT_API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"


class LLMProvider(Protocol):
    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        *,
        model: str,
        temperature: float = 0.3,
    ) -> ModelResponse: ...


class GLMProvider:
    def __init__(
        self,
        api_key: str | None = None,
        api_url: str = DEFAULT_API_URL,
        timeout: float = 90.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("ZHIPUAI_API_KEY") or os.environ.get("BIGMODEL_API_KEY")
        if not self.api_key:
            raise ValueError("Missing ZHIPUAI_API_KEY (or BIGMODEL_API_KEY)")
        self.api_url = api_url
        self.timeout = timeout

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        *,
        model: str,
        temperature: float = 0.3,
    ) -> ModelResponse:
        payload: dict[str, Any] = {
            "model": model,
            "messages": [m.to_api_dict() for m in messages],
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        request = urllib.request.Request(
            self.api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"GLM HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"GLM network error: {exc.reason}") from exc

        return parse_chat_completion(raw)


def parse_chat_completion(raw: dict[str, Any]) -> ModelResponse:
    choices = raw.get("choices") or []
    if not choices:
        raise RuntimeError(f"GLM response missing choices: {raw}")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        # Some models return content parts; flatten text.
        texts = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                texts.append(str(part.get("text") or ""))
            elif isinstance(part, str):
                texts.append(part)
        content = "\n".join(t for t in texts if t) or None

    tool_calls = message.get("tool_calls") or []
    if not isinstance(tool_calls, list):
        tool_calls = []

    normalized: list[dict[str, Any]] = []
    for call in tool_calls:
        if not isinstance(call, dict):
            continue
        fn = call.get("function") or {}
        normalized.append(
            {
                "id": call.get("id") or f"call_{len(normalized)}",
                "type": "function",
                "function": {
                    "name": fn.get("name") or "",
                    "arguments": fn.get("arguments") or "{}",
                },
            }
        )

    return ModelResponse(content=content, tool_calls=normalized, raw=raw)


class MockProvider:
    """Deterministic provider for tests."""

    def __init__(self, responses: list[ModelResponse]) -> None:
        self.responses = list(responses)
        self.calls: list[list[Message]] = []

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        *,
        model: str,
        temperature: float = 0.3,
    ) -> ModelResponse:
        self.calls.append(list(messages))
        if not self.responses:
            return ModelResponse(content="(mock empty)", tool_calls=[])
        return self.responses.pop(0)
