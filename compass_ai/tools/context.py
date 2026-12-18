"""Per-turn tool context. ToolContext is frozen, so counters live in the SourceRegistry."""

from __future__ import annotations

import uuid
from typing import Final

from compass_ai.types import SourceRef, ToolContext

MAX_SOURCES: Final = 12


class SourceRegistry:
	"""Numbers the sources of one answer as [1]..[12]. Not thread safe: one registry per turn."""

	def __init__(self) -> None:
		self._refs: dict[tuple[str, str], SourceRef] = {}
		self._calls = 0

	def add(self, doctype: str, docname: str, label: str) -> SourceRef | None:
		key = (doctype, docname)
		if key in self._refs:
			return self._refs[key]
		if len(self._refs) >= MAX_SOURCES:
			return None
		ref = SourceRef(doctype, docname, label, len(self._refs) + 1)
		self._refs[key] = ref
		return ref

	def as_list(self) -> tuple[SourceRef, ...]:
		return tuple(self._refs.values())

	def next_call(self) -> int:
		self._calls += 1
		return self._calls


def new_tool_context(
	user: str, conversation: str, message: str, blocks: frozenset[tuple[str, str]]
) -> ToolContext:
	return ToolContext(user, conversation, message, uuid.uuid4().hex, blocks, SourceRegistry())
