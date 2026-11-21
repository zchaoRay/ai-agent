from agent_runtime.budget import BudgetGuard
from agent_runtime.types import RunConfig


def test_max_steps_stops() -> None:
    guard = BudgetGuard(RunConfig(max_steps=2, max_wall_seconds=999, max_tool_calls=999))
    guard.start()
    assert guard.should_stop().should_stop is False
    guard.on_step()
    assert guard.should_stop().should_stop is False
    guard.on_step()
    status = guard.should_stop()
    assert status.should_stop is True
    assert status.reason == "max_steps"


def test_max_tool_calls_stops() -> None:
    guard = BudgetGuard(RunConfig(max_steps=99, max_wall_seconds=999, max_tool_calls=2))
    guard.start()
    guard.on_tool_call(1)
    assert guard.should_stop().should_stop is False
    guard.on_tool_call(1)
    status = guard.should_stop()
    assert status.should_stop is True
    assert status.reason == "max_tool_calls"
