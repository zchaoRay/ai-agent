"""High-level AgentRuntime facade."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from agent_runtime.context import ContextManager
from agent_runtime.loop import AgentLoop
from agent_runtime.prompt import PromptBuilder, load_role
from agent_runtime.provider_glm import GLMProvider
from agent_runtime.skills import SkillLoader
from agent_runtime.tools import ToolRegistry
from agent_runtime.types import Message, RunConfig, RunResult
from agent_runtime.builtin_tools.filesystem import register_filesystem_tools
from agent_runtime.builtin_tools.skills_tools import register_skill_tools


class AgentRuntime:
    def __init__(
        self,
        role_path: str | Path,
        *,
        workspace: str | Path = ".",
        skills_dir: str | Path | None = None,
        provider: Any | None = None,
        extra_tools: ToolRegistry | None = None,
    ) -> None:
        self.workspace = Path(workspace).resolve()
        self.role = load_role(role_path)
        self.skills = SkillLoader(skills_dir or (self.workspace / "skills"))
        self.provider = provider or GLMProvider()
        self.prompt = PromptBuilder(self.role, self.skills)

        self.tools = ToolRegistry()
        register_filesystem_tools(self.tools, self.workspace)
        register_skill_tools(self.tools, self.skills, self.role.allowed_skills)
        if extra_tools is not None:
            for name in extra_tools.names():
                spec = extra_tools.get(name)
                if spec is not None:
                    self.tools.register(
                        spec.name,
                        spec.description,
                        parameters=spec.parameters,
                        handler=spec.handler,
                    )

        if self.role.allowed_tools:
            self.tools = self.tools.filter(self.role.allowed_tools)

    def run(
        self,
        user_input: str,
        config: RunConfig | None = None,
        history: list[Message] | None = None,
    ) -> RunResult:
        cfg = self._merge_config(config)
        context = ContextManager(
            max_messages=cfg.context_max_messages,
            max_chars=cfg.context_max_chars,
        )

        def refresh_system(_ctx: ContextManager | None = None) -> None:
            context.set_system(self.prompt.build_system(self.skills.loaded()))

        refresh_system()
        if history:
            for msg in history:
                if msg.role in {"user", "assistant"} and msg.content:
                    context.append(Message(role=msg.role, content=msg.content))

        loop = AgentLoop(
            provider=self.provider,
            tools=self.tools,
            config=cfg,
            on_skill_loaded=refresh_system,
        )
        return loop.run(context, user_input)

    def _merge_config(self, config: RunConfig | None) -> RunConfig:
        if config is not None:
            return config
        defaults = self.prompt.merge_defaults()
        return RunConfig(
            model=str(defaults.get("model", "glm-4.5-flash")),
            max_steps=int(defaults.get("max_steps", 8)),
            max_wall_seconds=float(defaults.get("max_wall_seconds", 120)),
            max_tool_calls=int(defaults.get("max_tool_calls", 20)),
            context_max_messages=int(defaults.get("context_max_messages", 20)),
            context_max_chars=int(defaults.get("context_max_chars", 60_000)),
            temperature=float(defaults.get("temperature", 0.3)),
        )
