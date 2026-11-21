"""Tool registry and execution helpers."""

from __future__ import annotations

import inspect
import json
from typing import Any, Callable, Iterable

from agent_runtime.types import ToolResult, ToolSpec


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any] | None = None,
        handler: Callable[..., Any] | None = None,
    ) -> Callable[..., Any]:
        """Register a tool. Can be used as a decorator when handler is omitted."""

        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            schema = parameters or _infer_parameters(fn)
            self._tools[name] = ToolSpec(
                name=name,
                description=description,
                parameters=schema,
                handler=fn,
            )
            return fn

        if handler is not None:
            return decorator(handler)
        return decorator

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def filter(self, allowed: Iterable[str] | None) -> "ToolRegistry":
        if allowed is None:
            return self
        allowed_set = set(allowed)
        if not allowed_set:
            return self
        filtered = ToolRegistry()
        for name, spec in self._tools.items():
            if name in allowed_set:
                filtered._tools[name] = spec
        return filtered

    def to_openai_tools(self) -> list[dict[str, Any]]:
        tools: list[dict[str, Any]] = []
        for spec in self._tools.values():
            tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": spec.name,
                        "description": spec.description,
                        "parameters": spec.parameters,
                    },
                }
            )
        return tools

    def execute(self, name: str, arguments: dict[str, Any] | str | None) -> ToolResult:
        spec = self._tools.get(name)
        if spec is None:
            return ToolResult(ok=False, content="", error=f"Unknown tool: {name}")

        try:
            args = _normalize_args(arguments)
            result = spec.handler(**args)
            if isinstance(result, ToolResult):
                return result
            return ToolResult(ok=True, content=str(result))
        except TypeError as exc:
            return ToolResult(ok=False, content="", error=f"Bad arguments for {name}: {exc}")
        except Exception as exc:  # noqa: BLE001 - surface tool failures to the model
            return ToolResult(ok=False, content="", error=f"{type(exc).__name__}: {exc}")


def _normalize_args(arguments: dict[str, Any] | str | None) -> dict[str, Any]:
    if arguments is None:
        return {}
    if isinstance(arguments, dict):
        return arguments
    if isinstance(arguments, str):
        text = arguments.strip()
        if not text:
            return {}
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise TypeError("tool arguments must be a JSON object")
        return parsed
    raise TypeError("tool arguments must be dict or JSON string")


def _infer_parameters(fn: Callable[..., Any]) -> dict[str, Any]:
    sig = inspect.signature(fn)
    properties: dict[str, Any] = {}
    required: list[str] = []
    for name, param in sig.parameters.items():
        if name in {"self", "cls"}:
            continue
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            continue
        properties[name] = {"type": "string", "description": name}
        if param.default is inspect.Parameter.empty:
            required.append(name)
    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
    }
    if required:
        schema["required"] = required
    return schema
