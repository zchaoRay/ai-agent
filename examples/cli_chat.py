#!/usr/bin/env python3
"""Thin CLI to exercise the agent ReAct loop."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        os.environ.setdefault(key, value)


def main(argv: list[str] | None = None) -> int:
    _load_dotenv(ROOT / ".env")

    parser = argparse.ArgumentParser(description="Agent runtime CLI chat")
    parser.add_argument(
        "--role",
        default=os.environ.get("AGENT_ROLE", str(ROOT / "agents" / "researcher.yaml")),
        help="Path to agent role YAML",
    )
    parser.add_argument(
        "--workspace",
        default=os.environ.get("AGENT_WORKSPACE", str(ROOT)),
        help="Workspace root for filesystem tools",
    )
    parser.add_argument(
        "--skills-dir",
        default=str(ROOT / "skills"),
        help="Skills directory",
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        help="Single-shot prompt (omit for interactive REPL)",
    )
    args = parser.parse_args(argv)

    from agent_runtime import AgentRuntime

    runtime = AgentRuntime(
        role_path=args.role,
        workspace=args.workspace,
        skills_dir=args.skills_dir,
    )

    def run_once(text: str) -> None:
        result = runtime.run(text)
        print("\n=== answer ===")
        print(result.answer)
        print("\n=== steps ===")
        for step in result.steps:
            print(
                f"#{step.step} {step.kind} {step.elapsed_ms:.0f}ms "
                f"tokens~{step.tokens_est} :: {step.detail}"
            )
        print(f"\nstop_reason={result.stop_reason}")

    if args.prompt:
        run_once(args.prompt)
        return 0

    print("Agent runtime CLI. Empty line or Ctrl-D to exit.")
    while True:
        try:
            text = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            break
        try:
            run_once(text)
        except Exception as exc:  # noqa: BLE001
            print(f"error: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
