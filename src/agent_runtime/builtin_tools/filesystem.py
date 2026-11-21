"""Workspace-scoped filesystem tools."""

from __future__ import annotations

from pathlib import Path

from agent_runtime.tools import ToolRegistry
from agent_runtime.types import ToolResult


def register_filesystem_tools(registry: ToolRegistry, workspace: Path) -> None:
    root = workspace.resolve()

    def _resolve(path: str) -> Path:
        target = (root / (path or ".")).resolve()
        if not target.is_relative_to(root):
            raise PermissionError(f"Path escapes workspace: {path}")
        return target

    @registry.register(
        name="list_dir",
        description="List files and directories under a workspace-relative path.",
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative directory path. Use '.' for workspace root.",
                }
            },
            "required": [],
        },
    )
    def list_dir(path: str = ".") -> ToolResult:
        target = _resolve(path or ".")
        if not target.exists():
            return ToolResult(ok=False, content="", error=f"Not found: {path}")
        if not target.is_dir():
            return ToolResult(ok=False, content="", error=f"Not a directory: {path}")
        entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        lines = []
        for entry in entries[:200]:
            kind = "dir" if entry.is_dir() else "file"
            lines.append(f"{kind}\t{entry.relative_to(root)}")
        return ToolResult(ok=True, content="\n".join(lines) or "(empty)")

    @registry.register(
        name="read_file",
        description="Read a UTF-8 text file inside the workspace.",
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Workspace-relative file path.",
                },
                "max_chars": {
                    "type": "integer",
                    "description": "Max characters to return (default 8000).",
                },
            },
            "required": ["path"],
        },
    )
    def read_file(path: str, max_chars: int = 8000) -> ToolResult:
        target = _resolve(path)
        if not target.exists() or not target.is_file():
            return ToolResult(ok=False, content="", error=f"File not found: {path}")
        text = target.read_text(encoding="utf-8", errors="replace")
        limit = int(max_chars) if max_chars else 8000
        if len(text) > limit:
            text = text[:limit] + f"\n...[truncated {len(text) - limit} chars]"
        return ToolResult(ok=True, content=text)
