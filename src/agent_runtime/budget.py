"""Loop budget / stop conditions."""

from __future__ import annotations

import time
from dataclasses import dataclass

from agent_runtime.types import RunConfig


@dataclass
class BudgetStatus:
    should_stop: bool
    reason: str | None = None


class BudgetGuard:
    def __init__(self, config: RunConfig) -> None:
        self.config = config
        self.steps = 0
        self.tool_calls = 0
        self._started_at: float | None = None

    def start(self) -> None:
        self.steps = 0
        self.tool_calls = 0
        self._started_at = time.monotonic()

    @property
    def elapsed_seconds(self) -> float:
        if self._started_at is None:
            return 0.0
        return time.monotonic() - self._started_at

    def on_step(self) -> None:
        self.steps += 1

    def on_tool_call(self, count: int = 1) -> None:
        self.tool_calls += count

    def should_stop(self) -> BudgetStatus:
        if self._started_at is None:
            return BudgetStatus(False)

        if self.steps >= self.config.max_steps:
            return BudgetStatus(True, "max_steps")

        if self.elapsed_seconds >= self.config.max_wall_seconds:
            return BudgetStatus(True, "max_wall_seconds")

        if self.tool_calls >= self.config.max_tool_calls:
            return BudgetStatus(True, "max_tool_calls")

        return BudgetStatus(False)
