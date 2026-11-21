from pathlib import Path

from agent_runtime.context import ContextManager
from agent_runtime.loop import AgentLoop
from agent_runtime.provider_glm import MockProvider
from agent_runtime.tools import ToolRegistry
from agent_runtime.types import ModelResponse, RunConfig, ToolResult


def test_react_tool_then_final(tmp_path: Path) -> None:
    tools = ToolRegistry()

    @tools.register(
        name="ping",
        description="Return pong",
        parameters={"type": "object", "properties": {}},
    )
    def ping() -> ToolResult:
        return ToolResult(ok=True, content="pong")

    provider = MockProvider(
        [
            ModelResponse(
                content=None,
                tool_calls=[
                    {
                        "id": "1",
                        "type": "function",
                        "function": {"name": "ping", "arguments": "{}"},
                    }
                ],
            ),
            ModelResponse(content="done with pong", tool_calls=[]),
        ]
    )

    loop = AgentLoop(provider=provider, tools=tools, config=RunConfig(max_steps=5))
    ctx = ContextManager()
    ctx.set_system("test")
    result = loop.run(ctx, "please ping")

    assert result.stop_reason == "final"
    assert "pong" in result.answer or result.answer == "done with pong"
    assert any(s.kind == "tool" for s in result.steps)
    assert any(m.role == "tool" and m.content == "pong" for m in result.messages)


def test_budget_stops_before_third_model_call() -> None:
    tools = ToolRegistry()

    @tools.register(name="noop", description="noop", parameters={"type": "object", "properties": {}})
    def noop() -> str:
        return "ok"

    forever_tool = ModelResponse(
        content=None,
        tool_calls=[
            {
                "id": "x",
                "type": "function",
                "function": {"name": "noop", "arguments": "{}"},
            }
        ],
    )
    provider = MockProvider([forever_tool, forever_tool, forever_tool, forever_tool])
    loop = AgentLoop(
        provider=provider,
        tools=tools,
        config=RunConfig(max_steps=2, max_tool_calls=99, max_wall_seconds=999),
    )
    ctx = ContextManager()
    ctx.set_system("sys")
    result = loop.run(ctx, "loop")
    assert result.stop_reason == "max_steps"
    assert len(provider.calls) == 2
