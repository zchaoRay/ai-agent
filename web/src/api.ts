import type { Bot, ChatResponse } from "./types";

export async function fetchBots(): Promise<Bot[]> {
  const res = await fetch("/api/bots");
  if (!res.ok) {
    throw new Error(`Failed to load bots (${res.status})`);
  }
  return res.json();
}

export async function sendChat(input: {
  botId: string;
  message: string;
  history: { role: string; content: string }[];
}): Promise<ChatResponse> {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      bot_id: input.botId,
      message: input.message,
      history: input.history,
    }),
  });
  if (!res.ok) {
    let detail = `Chat failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json();
}
