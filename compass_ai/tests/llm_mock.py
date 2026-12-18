"""Adapted from frappe/flow/harness (flow_harness/model/mock.py), MIT licence.
Changes: async to sync, typed errors from compass_ai.exceptions.

Scripted stand-in for LLMClient: same public surface, no network.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence

from compass_ai.types import ChatMessage, ChatOptions, StreamEvent


def text_turn(text: str, tokens_in: int = 10, tokens_out: int = 5) -> list[StreamEvent]:
	return [
		StreamEvent("text", text=text),
		StreamEvent("finish", finish_reason="stop"),
		StreamEvent("usage", tokens_in=tokens_in, tokens_out=tokens_out),
	]


def tool_turn(name: str, arguments: dict, call_id: str = "call_1") -> list[StreamEvent]:
	return [
		StreamEvent("tool_call", text=json.dumps(arguments), call_index=0, call_id=call_id, call_name=name),
		StreamEvent("finish", finish_reason="tool_calls"),
		StreamEvent("usage", tokens_in=10, tokens_out=5),
	]


def sse_lines(*chunks: dict | str) -> list[str]:
	"""Wire lines for a stream: dicts become `data:` JSON, strings pass through, `[DONE]` is appended."""
	lines: list[str] = []
	for chunk in chunks:
		lines.append("data: " + (chunk if isinstance(chunk, str) else json.dumps(chunk)))
		lines.append("")
	lines.append("data: [DONE]")
	return lines


class FakeLLM:
	"""Plays `turns` in order, one per `chat_stream` call. An exception in `turns` is raised instead."""

	def __init__(self, turns: Sequence[list[StreamEvent] | Exception] = (), embeddings: list | None = None):
		self.turns = list(turns)
		self.embeddings = embeddings
		self.calls: list[tuple[Sequence[ChatMessage], ChatOptions]] = []
		self.closed = False

	@property
	def provider(self) -> str:
		return "fake"

	def chat_stream(self, messages: Sequence[ChatMessage], options: ChatOptions) -> Iterator[StreamEvent]:
		self.calls.append((messages, options))
		turn = self.turns.pop(0) if self.turns else text_turn("ok")
		if isinstance(turn, Exception):
			raise turn
		yield from turn

	def embed(self, texts: Sequence[str]) -> list[list[float]]:
		if not texts:
			return []
		return self.embeddings if self.embeddings is not None else [[0.0, 1.0] for _ in texts]

	def close(self) -> None:
		self.closed = True
