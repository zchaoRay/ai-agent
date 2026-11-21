"""ReAct tool-calling agent loop."""

from __future__ import annotations

import time
from typing import Any

from agent_runtime.budget import BudgetGuard
from agent_runtime.context import ContextManager, estimate_tokens
from agent_runtime.tools import ToolRegistry
from agent_runtime.types import Message, RunConfig, RunResult, StepLog


class AgentLoop:
    def __init__(
        self,
        provider: Any,
        tools: ToolRegistry,
        config: RunConfig,
        on_skill_loaded: Any | None = None,
    ) -> None:
        self.provider = provider
        self.tools = tools
        self.config = config
        self.on_skill_loaded = on_skill_loaded

    def run(self, context: ContextManager, user_input: str) -> RunResult:
        context.append(Message(role="user", content=user_input))
        budget = BudgetGuard(self.config)
        budget.start()
        steps: list[StepLog] = []
        openai_tools = self.tools.to_openai_tools()

        while True:
            status = budget.should_stop()
            if status.should_stop:
                answer = self._best_effort_answer(context)
                steps.append(
                    StepLog(
                        step=budget.steps,
                        elapsed_ms=budget.elapsed_seconds * 1000,
                        kind="stop",
                        detail=status.reason or "budget",
                        tokens_est=estimate_tokens(context.messages),
                    )
                )
                return RunResult(
                    answer=answer,
                    stop_reason=status.reason or "budget",
                    steps=steps,
                    messages=list(context.messages),
                )

            budget.on_step()
            step_started = time.monotonic()
            response = self.provider.chat(
                context.messages,
                tools=openai_tools or None,
                model=self.config.model,
                temperature=self.config.temperature,
            )

            if response.tool_calls:
                assistant = Message(
                    role="assistant",
                    content=response.content,
                    tool_calls=response.tool_calls,
                )
                context.append(assistant)

                tool_names: list[str] = []
                for call in response.tool_calls:
                    budget.on_tool_call(1)
                    fn = call.get("function") or {}
                    name = str(fn.get("name") or "")
                    raw_args = fn.get("arguments") or "{}"
                    tool_names.append(name)
                    result = self.tools.execute(name, raw_args)

                    if name == "load_skill" and result.ok and self.on_skill_loaded:
                        self.on_skill_loaded(context)

                    tool_msg = Message(
                        role="tool",
                        tool_call_id=str(call.get("id") or name),
                        name=name,
                        content=result.content if result.ok else f"ERROR: {result.error}",
                    )
                    context.append(tool_msg)

                steps.append(
                    StepLog(
                        step=budget.steps,
                        elapsed_ms=(time.monotonic() - step_started) * 1000,
                        kind="tool",
                        detail=",".join(tool_names),
                        tokens_est=estimate_tokens(context.messages),
                    )
                )
                continue

            # Final text answer.
            answer = (response.content or "").strip() or "(empty model response)"
            context.append(Message(role="assistant", content=answer))
            steps.append(
                StepLog(
                    step=budget.steps,
                    elapsed_ms=(time.monotonic() - step_started) * 1000,
                    kind="text",
                    detail=answer[:200],
                    tokens_est=estimate_tokens(context.messages),
                )
            )
            return RunResult(
                answer=answer,
                stop_reason="final",
                steps=steps,
                messages=list(context.messages),
            )

    def _best_effort_answer(self, context: ContextManager) -> str:
        for msg in reversed(context.messages):
            if msg.role == "assistant" and msg.content:
                return msg.content
            if msg.role == "tool" and msg.content:
                return f"(stopped) last tool result: {msg.content[:1000]}"
        return "(stopped by budget with no answer)"
