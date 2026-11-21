"""Skill discovery and loading (Cursor-style SKILL.md folders)."""

from __future__ import annotations

import re
from pathlib import Path

from agent_runtime.types import SkillInfo


_FRONT_MATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)


class SkillLoader:
    def __init__(self, skills_dir: str | Path) -> None:
        self.skills_dir = Path(skills_dir)
        self._loaded: dict[str, SkillInfo] = {}

    def discover(self) -> list[SkillInfo]:
        if not self.skills_dir.exists():
            return []
        skills: list[SkillInfo] = []
        for path in sorted(self.skills_dir.iterdir()):
            skill_md = path / "SKILL.md"
            if path.is_dir() and skill_md.is_file():
                skills.append(self._parse(path.name, skill_md))
        return skills

    def get(self, name: str) -> SkillInfo | None:
        for skill in self.discover():
            if skill.name == name:
                return skill
        return None

    def load(self, name: str) -> SkillInfo:
        skill = self.get(name)
        if skill is None:
            raise KeyError(f"Skill not found: {name}")
        self._loaded[name] = skill
        return skill

    def loaded(self) -> list[SkillInfo]:
        return list(self._loaded.values())

    def list_summaries(self) -> str:
        skills = self.discover()
        if not skills:
            return "(no skills found)"
        lines = [f"- {s.name}: {s.description}" for s in skills]
        return "\n".join(lines)

    def _parse(self, name: str, path: Path) -> SkillInfo:
        text = path.read_text(encoding="utf-8")
        description = f"Skill `{name}`"
        body = text
        match = _FRONT_MATTER_RE.match(text)
        if match:
            front, body = match.group(1), match.group(2)
            for line in front.splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    key = key.strip().lower()
                    value = value.strip().strip("\"'")
                    if key in {"description", "desc"}:
                        description = value
                    elif key == "name":
                        name = value
        else:
            # First non-empty markdown heading / paragraph as description.
            for line in text.splitlines():
                stripped = line.strip()
                if not stripped:
                    continue
                if stripped.startswith("#"):
                    description = stripped.lstrip("#").strip()
                else:
                    description = stripped[:160]
                break
        return SkillInfo(name=name, description=description, body=body.strip(), path=str(path))
