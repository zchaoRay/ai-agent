"""Role loading and system prompt assembly."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from agent_runtime.skills import SkillLoader
from agent_runtime.types import RoleDefinition, SkillInfo


def load_role(path: str | Path) -> RoleDefinition:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Role file must be a mapping: {path}")
    name = str(data.get("name") or Path(path).stem)
    system_prompt = str(data.get("system_prompt") or "").strip()
    if not system_prompt:
        raise ValueError(f"Role missing system_prompt: {path}")
    allowed_tools = list(data.get("allowed_tools") or [])
    allowed_skills = list(data.get("allowed_skills") or [])
    defaults = dict(data.get("defaults") or {})
    return RoleDefinition(
        name=name,
        system_prompt=system_prompt,
        allowed_tools=allowed_tools,
        allowed_skills=allowed_skills,
        defaults=defaults,
    )


class PromptBuilder:
    def __init__(self, role: RoleDefinition, skills: SkillLoader | None = None) -> None:
        self.role = role
        self.skills = skills

    def build_system(self, loaded_skills: list[SkillInfo] | None = None) -> str:
        parts: list[str] = [
            self.role.system_prompt.strip(),
            "",
            "You are running inside a ReAct tool-calling loop.",
            "Use tools when needed. When you have enough information, answer directly without tools.",
        ]

        if self.skills is not None:
            available = self.skills.discover()
            if self.role.allowed_skills:
                allowed = set(self.role.allowed_skills)
                available = [s for s in available if s.name in allowed]
            if available:
                parts.append("")
                parts.append("Available skills:")
                for skill in available:
                    parts.append(f"- {skill.name}: {skill.description}")
                parts.append("Use list_skills / load_skill to inspect skill instructions before following them.")

        loaded = loaded_skills or (self.skills.loaded() if self.skills else [])
        if loaded:
            parts.append("")
            parts.append("Loaded skill instructions:")
            for skill in loaded:
                parts.append(f"### skill:{skill.name}")
                parts.append(skill.body)

        return "\n".join(parts).strip()

    def merge_defaults(self, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
        merged = dict(self.role.defaults)
        if overrides:
            merged.update({k: v for k, v in overrides.items() if v is not None})
        return merged
