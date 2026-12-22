"""Realtime stream of one answer (design 8). Only delta and reasoning are bundled."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Sequence

import frappe
from frappe.realtime import get_user_room

from compass_ai.constants import STREAM_FLUSH_MS
from compass_ai.guardrails import redact_data
from compass_ai.types import SourceRef, StreamEvent, ToolCall, ToolResult

ARGS_SUMMARY_MAX_CHARS = 160
VALUE_MAX_CHARS = 40
# whole words of the argument name: "api_key" and "apiKey" are secrets, "keyword" is not
SECRET_WORDS = frozenset(
	{"password", "passwords", "token", "tokens", "secret", "secrets", "key", "keys", "apikey"}
)
NAME_WORDS = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
EVENT = "compass_chat"


def summarize_arguments(raw: str) -> str:
	"""`key=value` pairs for the UI. Never shows a value whose name looks like a secret."""
	try:
		data = json.loads(raw)
	except (TypeError, ValueError):
		return ""
	if not isinstance(data, dict):
		return ""
	parts = []
	# redact before the values are cut, a cut secret would no longer be recognised
	for name, value in redact_data(data).items():
		name = str(name)
		words = {word.lower() for word in NAME_WORDS.findall(name)}
		shown = "***" if words & SECRET_WORDS else str(value)[:VALUE_MAX_CHARS]
		parts.append(f"{name}={shown}")
	return ", ".join(parts)[:ARGS_SUMMARY_MAX_CHARS]


class StreamPublisher:
	def __init__(
		self,
		user: str,
		conversation: str,
		message: str,
		*,
		clock: Callable[[], float] = time.monotonic,
		send: Callable[..., None] = frappe.publish_realtime,
	) -> None:
		self.user, self.conversation, self.message = user, conversation, message
		self._clock, self._send = clock, send
		self._seq = 0
		self._pending: dict[str, list[str]] = {"text": [], "reasoning": []}
		self._last_send = clock()
		self._ended = False

	def _emit(self, type_: str, **fields) -> None:
		payload = {
			"conversation": self.conversation,
			"message": self.message,
			"seq": self._seq,
			"type": type_,
			**fields,
		}
		self._seq += 1
		terminal = type_ in ("done", "stopped", "error")
		# the end event goes out at commit so the saved message is readable when the UI reloads it
		# the room is explicit: with `user` alone a task id of the caller would win over the user
		self._send(
			event=EVENT,
			message=payload,
			room=get_user_room(self.user),
			user=self.user,
			after_commit=terminal,
		)
		self._last_send = self._clock()

	def start(self) -> None:
		self._emit("start")

	def add(self, ev: StreamEvent) -> None:
		if ev.kind in self._pending and ev.text:
			self._pending[ev.kind].append(ev.text)

	def due(self) -> bool:
		return self._clock() - self._last_send >= STREAM_FLUSH_MS / 1000

	def flush(self) -> None:
		for kind, type_ in (("text", "delta"), ("reasoning", "reasoning")):
			if self._pending[kind]:
				text = "".join(self._pending[kind])
				self._pending[kind] = []
				self._emit(type_, text=text)
		self._last_send = self._clock()

	def tool_start(self, call: ToolCall) -> None:
		self.flush()
		self._emit("tool_start", call_id=call.id, name=call.name, summary=summarize_arguments(call.arguments))

	def tool_end(self, call: ToolCall, result: ToolResult, duration_ms: int) -> None:
		fields = {"call_id": call.id, "name": call.name, "duration_ms": duration_ms}
		if result.ok:
			self._emit("tool_end", status="ok", **fields)
		else:
			self._emit("tool_end", status="error", error_code=result.error_code, **fields)

	def action(self, call_id: str, action: dict) -> None:
		"""A write call became a proposal that waits for the user. `action` is the action dict of the API."""
		self.flush()
		self._emit("action", call_id=call_id, action=action)

	def notice(self, code: str) -> None:
		self._emit("notice", code=code)

	def _end(self) -> None:
		if self._ended:
			raise RuntimeError("stream already ended")
		self.flush()
		self._ended = True

	def done(self, tokens_in: int, tokens_out: int, reason: str, sources: Sequence[SourceRef] = ()) -> None:
		self._end()
		if sources:
			self._ended = False
			self._emit(
				"sources",
				sources=[
					{"n": s.n, "doctype": s.doctype, "docname": s.docname, "label": s.label} for s in sources
				],
			)
			self._ended = True
		self._emit("done", tokens_in=tokens_in, tokens_out=tokens_out, reason=reason)

	def stopped(self) -> None:
		self._end()
		self._emit("stopped")

	def error(self, error_kind: str, error_id: str | None = None) -> None:
		self._end()
		extra = {"error_id": error_id} if error_id else {}
		self._emit("error", error_kind=error_kind, **extra)
