"""Conversation context window management."""

from __future__ import annotations

from agent_runtime.types import Message


def estimate_chars(messages: list[Message]) -> int:
    total = 0
    for msg in messages:
        if msg.content:
            total += len(msg.content)
        if msg.tool_calls:
            total += len(str(msg.tool_calls))
    return total


def estimate_tokens(messages: list[Message]) -> int:
    return max(1, estimate_chars(messages) // 4) if messages else 0


class ContextManager:
    """Keeps recent messages; compresses older ones into a summary note."""

    def __init__(
        self,
        max_messages: int = 20,
        max_chars: int = 60_000,
    ) -> None:
        self.max_messages = max_messages
        self.max_chars = max_chars
        self.messages: list[Message] = []
        self._summary: str | None = None

    def set_system(self, content: str) -> None:
        if self.messages and self.messages[0].role == "system":
            self.messages[0] = Message(role="system", content=content)
        else:
            self.messages.insert(0, Message(role="system", content=content))
        # Re-apply summary marker without dropping recent turns.
        system = self.messages[0]
        body = self.messages[1:]
        self.messages = self._with_summary(system, body)

    def append(self, message: Message) -> None:
        self.messages.append(message)
        self.trim()

    def extend(self, messages: list[Message]) -> None:
        self.messages.extend(messages)
        self.trim()

    def trim(self) -> None:
        system = self.messages[0] if self.messages and self.messages[0].role == "system" else None
        body = self.messages[1:] if system else list(self.messages)

        # Keep last N non-system messages.
        if len(body) > self.max_messages:
            dropped = body[: -self.max_messages]
            body = body[-self.max_messages :]
            self._absorb_dropped(dropped)

        # Char budget: drop oldest until under limit, but keep the newest message.
        while len(body) > 1 and estimate_chars(self._with_summary(system, body)) > self.max_chars:
            dropped = [body.pop(0)]
            self._absorb_dropped(dropped)

        # If still over budget with a single body message, shrink the summary.
        while self._summary and estimate_chars(self._with_summary(system, body)) > self.max_chars:
            self._summary = self._summary[len(self._summary) // 3 :]
            if len(self._summary) < 32:
                self._summary = None
                break

        self.messages = self._with_summary(system, body)

    def _with_summary(
        self,
        system: Message | None,
        body: list[Message],
    ) -> list[Message]:
        rebuilt: list[Message] = []
        if system:
            content = system.content or ""
            marker = "\n\n[context_summary]\n"
            if marker in content:
                content = content.split(marker, 1)[0]
            if self._summary:
                content = content + marker + self._summary
            rebuilt.append(Message(role="system", content=content))
        rebuilt.extend(body)
        return rebuilt

    def _absorb_dropped(self, dropped: list[Message]) -> None:
        if not dropped:
            return
        snippets: list[str] = []
        for msg in dropped:
            role = msg.role
            text = (msg.content or "").strip()
            if msg.tool_calls:
                text = text or f"tool_calls={msg.tool_calls}"
            if text:
                snippets.append(f"{role}: {text[:400]}")
        blob = " | ".join(snippets)
        if self._summary:
            self._summary = (self._summary + " | " + blob)[-4000:]
        else:
            self._summary = blob[-4000:]

    def to_api_messages(self) -> list[dict]:
        return [m.to_api_dict() for m in self.messages]
