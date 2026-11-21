# ai-agent

Python **Agent Loop Runtime（底座）**: ReAct tool-calling loop with context control, budgets, tools, skills, and GLM.

Design / implementation notes: [docs/implementation-plan.md](docs/implementation-plan.md)

## Setup

```bash
cd ai-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# put your key in .env:
# ZHIPUAI_API_KEY=...
```

## Run tests (no network)

```bash
pytest
```

## Run CLI

```bash
python examples/cli_chat.py "List the project root and briefly say what you see."
```

Interactive:

```bash
python examples/cli_chat.py
```

## Layout

| Path | Role |
|------|------|
| `src/agent_runtime/` | Runtime 底座 (loop, budget, context, GLM, tools, skills) |
| `agents/` | Role YAML definitions |
| `skills/` | Skill packs (`SKILL.md`) |
| `tools_builtin/` | Filesystem + skill tools |
| `examples/cli_chat.py` | Demo CLI |
| `docs/` | Design / implementation docs |

## Env vars

| Variable | Meaning |
|----------|---------|
| `ZHIPUAI_API_KEY` | GLM / BigModel API key |
| `GLM_MODEL` | Optional default model name |
| `AGENT_ROLE` | Path to role YAML |
| `AGENT_WORKSPACE` | Workspace root for file tools |
