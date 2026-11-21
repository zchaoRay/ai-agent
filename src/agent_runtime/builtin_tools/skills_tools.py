"""Tools for discovering and loading skills."""

from __future__ import annotations

from agent_runtime.skills import SkillLoader
from agent_runtime.tools import ToolRegistry
from agent_runtime.types import ToolResult


def register_skill_tools(
    registry: ToolRegistry,
    skills: SkillLoader,
    allowed_skills: list[str] | None = None,
) -> None:
    allowed = set(allowed_skills or [])

    def _filter_name(name: str) -> bool:
        return not allowed or name in allowed

    @registry.register(
        name="list_skills",
        description="List available skills and short descriptions.",
        parameters={"type": "object", "properties": {}},
    )
    def list_skills() -> ToolResult:
        items = [s for s in skills.discover() if _filter_name(s.name)]
        if not items:
            return ToolResult(ok=True, content="(no skills)")
        lines = [f"- {s.name}: {s.description}" for s in items]
        return ToolResult(ok=True, content="\n".join(lines))

    @registry.register(
        name="load_skill",
        description="Load a skill's SKILL.md instructions into the agent context.",
        parameters={
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Skill folder name.",
                }
            },
            "required": ["name"],
        },
    )
    def load_skill(name: str) -> ToolResult:
        if not _filter_name(name):
            return ToolResult(ok=False, content="", error=f"Skill not allowed: {name}")
        try:
            skill = skills.load(name)
        except KeyError as exc:
            return ToolResult(ok=False, content="", error=str(exc))
        return ToolResult(
            ok=True,
            content=f"Loaded skill `{skill.name}`.\n\n{skill.body}",
        )
