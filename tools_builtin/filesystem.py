"""Compatibility shim — implementation lives in agent_runtime.builtin_tools."""

from agent_runtime.builtin_tools.filesystem import register_filesystem_tools

__all__ = ["register_filesystem_tools"]
