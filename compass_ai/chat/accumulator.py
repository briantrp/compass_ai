"""Collects the events of one model call: text, usage, finish reason and tool calls."""

from __future__ import annotations

from compass_ai.types import ChatMessage, StreamEvent, ToolCall


class Accumulator:
	def __init__(self) -> None:
		self.text = ""
		self.tokens_in = 0
		self.tokens_out = 0
		self.finish_reason = ""
		self._calls: dict[int, dict[str, str]] = {}

	def add(self, ev: StreamEvent) -> None:
		if ev.kind == "text":
			self.text += ev.text
		elif ev.kind == "usage":
			self.tokens_in += ev.tokens_in
			self.tokens_out += ev.tokens_out
		elif ev.kind == "finish":
			self.finish_reason = ev.finish_reason
		elif ev.kind == "tool_call":
			entry = self._calls.setdefault(ev.call_index, {"id": "", "name": "", "args": ""})
			if ev.call_id:
				entry["id"] = ev.call_id
			if ev.call_name:
				entry["name"] = ev.call_name
			entry["args"] += ev.text

	@property
	def calls(self) -> tuple[ToolCall, ...]:
		# a provider may omit the id: a stable one is made so every call can be answered
		return tuple(
			ToolCall(e["id"] or f"call_{i}", e["name"], e["args"])
			for i, e in sorted(self._calls.items())
			if e["name"]
		)

	def as_assistant_message(self) -> ChatMessage:
		return ChatMessage("assistant", self.text, tool_calls=self.calls)
