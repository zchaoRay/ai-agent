export type Bot = {
  id: string;
  name: string;
  description: string;
  path: string;
};

export type Step = {
  step: number;
  elapsed_ms: number;
  kind: string;
  detail: string;
  tokens_est: number;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  steps?: Step[];
  stopReason?: string;
};

export type Session = {
  id: string;
  botId: string;
  title: string;
  messages: ChatMessage[];
  updatedAt: number;
};

export type ChatResponse = {
  answer: string;
  stop_reason: string;
  steps: Step[];
  bot_id: string;
  bot_name: string;
};
