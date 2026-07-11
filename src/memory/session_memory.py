"""
A simple turn-based chat history. Streamlit session wiring (keeping one
of these per browser session) happens in Phase 4 — this class itself has
no Streamlit dependency so it's easily testable standalone.
"""
from dataclasses import dataclass, field
from typing import List

from src.config import settings


@dataclass
class Turn:
    user: str
    assistant: str


@dataclass
class SessionMemory:
    turns: List[Turn] = field(default_factory=list)

    def add_turn(self, user_message: str, assistant_message: str):
        self.turns.append(Turn(user=user_message, assistant=assistant_message))
        max_turns = settings.MAX_HISTORY_TURNS
        if len(self.turns) > max_turns:
            self.turns = self.turns[-max_turns:]

    def as_prompt_text(self) -> str:
        if not self.turns:
            return "(no prior conversation)"
        lines = []
        for t in self.turns:
            lines.append(f"User: {t.user}")
            lines.append(f"Assistant: {t.assistant}")
        return "\n".join(lines)

    def clear(self):
        self.turns = []