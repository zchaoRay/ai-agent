"""FastAPI gateway: bots + chat over AgentRuntime."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from api.dotenv_util import load_dotenv  # noqa: E402
from agent_runtime import AgentRuntime  # noqa: E402
from agent_runtime.prompt import load_role  # noqa: E402
from agent_runtime.types import Message  # noqa: E402

load_dotenv(ROOT / ".env")

AGENTS_DIR = ROOT / "agents"
SKILLS_DIR = ROOT / "skills"
WORKSPACE = Path(
    __import__("os").environ.get("AGENT_WORKSPACE", str(ROOT))
).resolve()

app = FastAPI(title="ai-agent API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class HistoryItem(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    bot_id: str = Field(..., description="Agent yaml stem, e.g. researcher")
    message: str
    history: list[HistoryItem] = Field(default_factory=list)


class StepOut(BaseModel):
    step: int
    elapsed_ms: float
    kind: str
    detail: str
    tokens_est: int = 0


class ChatResponse(BaseModel):
    answer: str
    stop_reason: str
    steps: list[StepOut]
    bot_id: str
    bot_name: str


class BotOut(BaseModel):
    id: str
    name: str
    description: str
    path: str


def _bot_description(system_prompt: str) -> str:
    lines = [ln.strip() for ln in system_prompt.splitlines() if ln.strip()]
    if not lines:
        return "Agent"
    text = lines[0]
    return text if len(text) <= 100 else text[:97] + "..."


def list_bot_files() -> list[Path]:
    if not AGENTS_DIR.is_dir():
        return []
    return sorted(AGENTS_DIR.glob("*.yaml"))


@lru_cache(maxsize=16)
def get_runtime(bot_id: str) -> AgentRuntime:
    path = AGENTS_DIR / f"{bot_id}.yaml"
    if not path.is_file():
        raise FileNotFoundError(bot_id)
    return AgentRuntime(
        role_path=path,
        workspace=WORKSPACE,
        skills_dir=SKILLS_DIR,
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/bots", response_model=list[BotOut])
def bots() -> list[BotOut]:
    out: list[BotOut] = []
    for path in list_bot_files():
        role = load_role(path)
        out.append(
            BotOut(
                id=path.stem,
                name=role.name,
                description=_bot_description(role.system_prompt),
                path=str(path.relative_to(ROOT)),
            )
        )
    return out


@app.post("/api/chat", response_model=ChatResponse)
def chat(body: ChatRequest) -> ChatResponse:
    message = body.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="message is required")

    path = AGENTS_DIR / f"{body.bot_id}.yaml"
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Unknown bot: {body.bot_id}")

    try:
        runtime = get_runtime(body.bot_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Failed to load bot: {exc}") from exc

    history = [
        Message(role=item.role, content=item.content)
        for item in body.history
        if item.role in {"user", "assistant"} and item.content.strip()
    ]

    try:
        result = runtime.run(message, history=history)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    role = load_role(path)
    return ChatResponse(
        answer=result.answer,
        stop_reason=result.stop_reason,
        steps=[
            StepOut(
                step=s.step,
                elapsed_ms=s.elapsed_ms,
                kind=s.kind,
                detail=s.detail,
                tokens_est=s.tokens_est,
            )
            for s in result.steps
        ],
        bot_id=body.bot_id,
        bot_name=role.name,
    )


def main() -> None:
    import uvicorn

    uvicorn.run("api.main:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()
