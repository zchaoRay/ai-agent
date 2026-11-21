from agent_runtime.context import ContextManager
from agent_runtime.types import Message


def test_keeps_recent_messages() -> None:
    ctx = ContextManager(max_messages=3, max_chars=10_000)
    ctx.set_system("system")
    for i in range(5):
        ctx.append(Message(role="user", content=f"m{i}"))
    body = [m for m in ctx.messages if m.role != "system"]
    assert len(body) == 3
    assert body[0].content == "m2"
    assert "context_summary" in (ctx.messages[0].content or "")


def test_char_budget_trims() -> None:
    ctx = ContextManager(max_messages=50, max_chars=80)
    ctx.set_system("sys")
    ctx.append(Message(role="user", content="a" * 100))
    ctx.append(Message(role="assistant", content="short"))
    assert any(m.role == "assistant" for m in ctx.messages)
    assert len(ctx.messages[0].content or "") >= len("sys")
