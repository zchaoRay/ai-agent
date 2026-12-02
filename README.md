# ai-agent

Python **Agent Loop Runtime（底座）**: ReAct tool-calling loop with context control, budgets, tools, skills, and GLM.

Design / implementation notes:

- [docs/implementation-plan.md](docs/implementation-plan.md)
- [docs/frontend-ui-feasibility.md](docs/frontend-ui-feasibility.md)

## Setup

```bash
cd ai-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,api]"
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

## Run Web UI (Devin-style shell + real agent)

Terminal 1 — API:

```bash
source .venv/bin/activate
pip install -e ".[api]"
uvicorn api.main:app --reload --port 8000
```

Terminal 2 — Frontend:

```bash
cd web
npm install
npm run dev
```

Open http://127.0.0.1:5173

- Left: **Bots** (from `agents/*.yaml`) and **Sessions** (browser localStorage)
- Main: chat bubbles + collapsible **Activity** steps from the ReAct loop
- API key stays in backend `.env` only

## Layout

| Path | Role |
|------|------|
| `src/agent_runtime/` | Runtime 底座 (loop, budget, context, GLM, tools, skills) |
| `api/` | FastAPI gateway (`/api/bots`, `/api/chat`) |
| `web/` | React + Vite chat workbench |
| `agents/` | Role YAML definitions (= Bots) |
| `skills/` | Skill packs (`SKILL.md`) |
| `tools_builtin/` | Filesystem + skill tools |
| `examples/cli_chat.py` | Demo CLI |
| `docs/` | Design / implementation docs |

## Env vars

| Variable | Meaning |
|----------|---------|
| `ZHIPUAI_API_KEY` | GLM / BigModel API key |
| `GLM_MODEL` | Optional default model name |
| `AGENT_ROLE` | Path to role YAML (CLI) |
| `AGENT_WORKSPACE` | Workspace root for file tools |
