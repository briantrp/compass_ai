"""State of one chat turn."""

from __future__ import annotations

from dataclasses import dataclass, field

from compass_ai.chat.accumulator import Accumulator
from compass_ai.chat.stream import StreamPublisher
from compass_ai.constants import REASONING_MAX_CHARS
from compass_ai.types import RedactionOptions, ToolContext


@dataclass
class Turn:
	message: str
	conversation: str
	owner: str
	nonce: str
	ctx: ToolContext
	pub: StreamPublisher
	acc: Accumulator
	started: float
	tokens_in: int = 0
	tokens_out: int = 0
	last_db_flush: float = 0.0
	provider: str = ""
	tool_log: list[dict] = field(default_factory=list)
	notice_cut: bool = False
	limit_hit: bool = False
	reasoning: str = ""
	reasoning_gap: bool = False
	empty_retries: int = 0
	redaction: RedactionOptions = field(default_factory=RedactionOptions)
	redacted: set[str] = field(default_factory=set)
	redaction_told: bool = False

	def add_reasoning(self, text: str) -> None:
		"""Thinking of all steps, capped; steps are separated by a blank line."""
		if not text or len(self.reasoning) >= REASONING_MAX_CHARS:
			return
		if self.reasoning_gap:
			text, self.reasoning_gap = "\n\n" + text, False
		self.reasoning = (self.reasoning + text)[:REASONING_MAX_CHARS]
