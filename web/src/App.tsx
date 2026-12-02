import { FormEvent, useEffect, useMemo, useState } from "react";
import { fetchBots, sendChat } from "./api";
import { loadSessions, saveSessions, uid } from "./sessionStore";
import type { Bot, ChatMessage, Session } from "./types";

const AVATAR_COLORS = ["#2f6fed", "#0f766e", "#b45309", "#7c3aed", "#be123c"];

function avatarColor(id: string): string {
  let hash = 0;
  for (const ch of id) hash = (hash + ch.charCodeAt(0) * 17) % AVATAR_COLORS.length;
  return AVATAR_COLORS[hash];
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("");
}

export default function App() {
  const [bots, setBots] = useState<Bot[]>([]);
  const [sessions, setSessions] = useState<Session[]>(() => loadSessions());
  const [activeBotId, setActiveBotId] = useState<string>("");
  const [activeSessionId, setActiveSessionId] = useState<string>("");
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchBots()
      .then((list) => {
        setBots(list);
        if (!activeBotId && list[0]) setActiveBotId(list[0].id);
      })
      .catch((err: Error) => setError(err.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    saveSessions(sessions);
  }, [sessions]);

  const activeBot = useMemo(
    () => bots.find((b) => b.id === activeBotId) ?? bots[0],
    [bots, activeBotId],
  );

  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeSessionId) ?? null,
    [sessions, activeSessionId],
  );

  const botSessions = useMemo(
    () =>
      sessions
        .filter((s) => s.botId === (activeBot?.id ?? ""))
        .sort((a, b) => b.updatedAt - a.updatedAt),
    [sessions, activeBot],
  );

  function ensureSession(botId: string): Session {
    if (activeSession && activeSession.botId === botId) return activeSession;
    const existing = sessions.find((s) => s.botId === botId);
    if (existing) {
      setActiveSessionId(existing.id);
      return existing;
    }
    const created: Session = {
      id: uid("sess"),
      botId,
      title: "New session",
      messages: [],
      updatedAt: Date.now(),
    };
    setSessions((prev) => [created, ...prev]);
    setActiveSessionId(created.id);
    return created;
  }

  function createSession() {
    if (!activeBot) return;
    const created: Session = {
      id: uid("sess"),
      botId: activeBot.id,
      title: "New session",
      messages: [],
      updatedAt: Date.now(),
    };
    setSessions((prev) => [created, ...prev]);
    setActiveSessionId(created.id);
    setError(null);
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!activeBot || busy) return;
    const text = draft.trim();
    if (!text) return;

    const session = ensureSession(activeBot.id);
    const userMsg: ChatMessage = {
      id: uid("msg"),
      role: "user",
      content: text,
    };

    setDraft("");
    setBusy(true);
    setError(null);
    setSessions((prev) =>
      prev.map((s) =>
        s.id === session.id
          ? {
              ...s,
              title: s.messages.length === 0 ? text.slice(0, 48) : s.title,
              messages: [...s.messages, userMsg],
              updatedAt: Date.now(),
            }
          : s,
      ),
    );

    try {
      const history = session.messages.map((m) => ({
        role: m.role,
        content: m.content,
      }));
      const result = await sendChat({
        botId: activeBot.id,
        message: text,
        history,
      });
      const assistantMsg: ChatMessage = {
        id: uid("msg"),
        role: "assistant",
        content: result.answer,
        steps: result.steps,
        stopReason: result.stop_reason,
      };
      setSessions((prev) =>
        prev.map((s) =>
          s.id === session.id
            ? {
                ...s,
                messages: [...s.messages, assistantMsg],
                updatedAt: Date.now(),
              }
            : s,
        ),
      );
    } catch (err) {
      const message = err instanceof Error ? err.message : "Request failed";
      setError(message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <aside className="rail" aria-label="App rail">
        <div className="brand-mark" title="ai-agent">
          a
        </div>
        <button className="rail-btn active" title="Chat" type="button">
          ⌂
        </button>
        <button className="rail-btn" title="Sessions" type="button">
          ◇
        </button>
        <div className="rail-spacer" />
        <button className="rail-btn" title="Settings" type="button">
          ⚙
        </button>
      </aside>

      <aside className="sidebar">
        <div className="sidebar-head">
          <h1>ai-agent</h1>
          <p>Bots, sessions, and tool activity</p>
        </div>

        <div className="section">
          <div className="section-label">Bots</div>
          <div className="bot-list">
            {bots.map((bot) => (
              <button
                key={bot.id}
                type="button"
                className={`bot-item ${activeBot?.id === bot.id ? "active" : ""}`}
                onClick={() => {
                  setActiveBotId(bot.id);
                  const next = sessions.find((s) => s.botId === bot.id);
                  setActiveSessionId(next?.id ?? "");
                }}
              >
                <div className="bot-row">
                  <span className="avatar" style={{ background: avatarColor(bot.id) }}>
                    {initials(bot.name)}
                  </span>
                  <span className="bot-copy">
                    <span className="name">{bot.name}</span>
                    <span className="desc">{bot.description}</span>
                  </span>
                </div>
              </button>
            ))}
            {bots.length === 0 && (
              <div className="session-item">
                <span className="meta">Start the API to load bots…</span>
              </div>
            )}
          </div>
        </div>

        <div className="section">
          <div className="section-label">Sessions</div>
          <div className="session-list">
            {botSessions.map((session) => (
              <button
                key={session.id}
                type="button"
                className={`session-item ${activeSessionId === session.id ? "active" : ""}`}
                onClick={() => setActiveSessionId(session.id)}
              >
                <span className="name">{session.title}</span>
                <span className="meta">
                  {session.messages.length} messages ·{" "}
                  {new Date(session.updatedAt).toLocaleString()}
                </span>
              </button>
            ))}
            {botSessions.length === 0 && (
              <div className="session-item">
                <span className="meta">No sessions yet for this bot</span>
              </div>
            )}
          </div>
        </div>

        <div className="sidebar-foot">
          <button className="new-session" type="button" onClick={createSession}>
            + New session
          </button>
        </div>
      </aside>

      <main className="main">
        <div className="topbar">
          <div className="crumbs">
            <strong>{activeBot?.name ?? "Bot"}</strong>
            {" · "}
            {activeSession?.title ?? "New session"}
          </div>
          <div className="hint">GLM · ReAct runtime</div>
        </div>

        <div className="chat">
          {!activeSession || activeSession.messages.length === 0 ? (
            <div className="empty">
              <h2>{activeBot?.name ?? "ai-agent"}</h2>
              <p>
                Plan a task, inspect the workspace, or ask the bot to use tools. Activity
                steps will appear under each reply.
              </p>
            </div>
          ) : (
            <div className="thread">
              {activeSession.messages.map((msg) => (
                <div key={msg.id} className={`row ${msg.role}`}>
                  <div className="bubble">
                    {msg.content}
                    {msg.role === "assistant" && msg.steps && msg.steps.length > 0 && (
                      <div className="activity">
                        {msg.steps.map((step) => (
                          <details key={`${msg.id}-${step.step}-${step.kind}`}>
                            <summary>
                              #{step.step} {step.kind} · {Math.round(step.elapsed_ms)}ms
                              {step.kind === "tool" ? ` · ${step.detail}` : ""}
                            </summary>
                            <pre>{step.detail}</pre>
                          </details>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              {busy && <div className="typing">Agent is working…</div>}
            </div>
          )}
        </div>

        <div className="composer-wrap">
          {error && <div className="error">{error}</div>}
          <form className="composer" onSubmit={onSubmit}>
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Plan a feature, inspect files, or ask a question…"
              rows={3}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void onSubmit(e);
                }
              }}
            />
            <div className="composer-bar">
              <span className="hint">Enter to send · Shift+Enter for newline</span>
              <button className="send" type="submit" disabled={busy || !draft.trim()}>
                {busy ? "Running…" : "Send"}
              </button>
            </div>
          </form>
        </div>
      </main>
    </div>
  );
}
