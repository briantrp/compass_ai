"""Small pure-ish helpers of the turn loop, split out to keep loop.py readable."""

from __future__ import annotations

from collections.abc import Sequence

from compass_ai import usage
from compass_ai.chat import page_context, service
from compass_ai.chat.accumulator import Accumulator
from compass_ai.chat.stream import StreamPublisher
from compass_ai.llm.prompts import estimate_tokens  # noqa: F401  (re-export for tests)
from compass_ai.tools.registry import ERROR_TEXTS
from compass_ai.types import ChatMessage, ToolCall


def split_question(rows: Sequence[ChatMessage]) -> tuple[str, tuple[ChatMessage, ...]]:
	"""The newest user row before the answer is the question, the rest is history."""
	rows = list(rows)
	for i in range(len(rows) - 1, -1, -1):
		if rows[i].role == "user":
			return rows[i].content, tuple(rows[:i])
	return "", tuple(rows)


def refuse_all(acc: Accumulator, code: str, nonce: str = "") -> list[ChatMessage]:
	"""Every tool_call_id needs an answer or the provider rejects the next request."""
	text = ERROR_TEXTS.get(code, "The call was not run.")
	return [ChatMessage("tool", text, tool_call_id=c.id) for c in acc.calls]


def limit_message(call: ToolCall) -> ChatMessage:
	return ChatMessage("tool", ERROR_TEXTS["tool_limit"], tool_call_id=call.id)


def fallback_counts(messages: Sequence[ChatMessage], acc: Accumulator) -> tuple[int, int]:
	"""Some providers send no usage: estimate with the same formula as the budget."""
	if acc.tokens_in or acc.tokens_out:
		return acc.tokens_in, acc.tokens_out
	return (
		usage.estimate_tokens(sum(len(m.content) for m in messages)),
		usage.estimate_tokens(len(acc.text)),
	)


def current_page(pub: StreamPublisher, msg, conv, owner: str) -> page_context.PageContext:
	stored = service.load_page_ref(conv.name, msg)
	if stored is None:
		return page_context.PageContext("none")
	# fresh read and fresh check: the document or the user's rights may have changed since sending
	page = page_context.build(page_context.PageRef(*stored), owner)
	if page.status != "ok":
		pub.notice(f"page_context_{page.status}")
	return page
