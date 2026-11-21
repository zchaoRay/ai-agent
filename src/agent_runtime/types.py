"""Shared types for the agent runtime."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Message:
    role: str
    content: str | None = None
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] | None = None

    def to_api_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"role": self.role}
        if self.content is not None:
            data["content"] = self.content
        if self.name is not None:
            data["name"] = self.name
        if self.tool_call_id is not None:
            data["tool_call_id"] = self.tool_call_id
        if self.tool_calls is not None:
            data["tool_calls"] = self.tool_calls
        return data


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., Any]


@dataclass
class ToolResult:
    ok: bool
    content: str
    error: str | None = None


@dataclass
class RunConfig:
    model: str = "glm-4.5-flash"
    max_steps: int = 8
    max_wall_seconds: float = 120.0
    max_tool_calls: int = 20
    context_max_messages: int = 20
    context_max_chars: int = 60_000
    temperature: float = 0.3


@dataclass
class StepLog:
    step: int
    elapsed_ms: float
    kind: str  # "tool" | "text" | "stop"
    detail: str
    tokens_est: int = 0


@dataclass
class RunResult:
    answer: str
    stop_reason: str
    steps: list[StepLog] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)


@dataclass
class RoleDefinition:
    name: str
    system_prompt: str
    allowed_tools: list[str] = field(default_factory=list)
    allowed_skills: list[str] = field(default_factory=list)
    defaults: dict[str, Any] = field(default_factory=dict)


@dataclass
class SkillInfo:
    name: str
    description: str
    body: str
    path: str


@dataclass
class ModelResponse:
    content: str | None
    tool_calls: list[dict[str, Any]]
    raw: dict[str, Any] = field(default_factory=dict)
