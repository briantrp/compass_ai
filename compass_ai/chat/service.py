"""Chat service: plain functions. The caller (P19) already checked role, rights and AI state.
No commit here: the request or the job owns the transaction."""

from __future__ import annotations

import json
from dataclasses import dataclass

import frappe
from frappe.model.document import Document
from frappe.utils import add_to_date, now_datetime

from compass_ai.chat.errors import reject
from compass_ai.constants import (
	CHAT_JOB_TIMEOUT_S,
	HISTORY_MAX_MESSAGES,
	MAX_CONCURRENT_TURNS,
	MESSAGE_CONTENT_MAX_CHARS,
	REASONING_MAX_CHARS,
	STALE_MESSAGE_S,
)
from compass_ai.guardrails import redact
from compass_ai.redaction_options import current_options
from compass_ai.types import ChatMessage

TITLE_MAX_CHARS = 60
MESSAGE = "Compass Message"
CONVERSATION = "Compass Conversation"


@dataclass(frozen=True, slots=True)
class TurnStart:
	conversation: str
	user_message: str
	assistant_message: str
	job_id: str
	redacted: tuple[str, ...] = ()  # kinds only, never values


def _cutoff():
	return add_to_date(now_datetime(), seconds=-STALE_MESSAGE_S)


def _new_conversation(text: str, context_doctype: str | None, context_name: str | None) -> str:
	doc = frappe.get_doc(
		{
			"doctype": CONVERSATION,
			"title": text[:TITLE_MAX_CHARS],
			"context_doctype": context_doctype or "",
			"context_name": context_name or "",
			"last_message_at": now_datetime(),
		}
	)
	# Compass User has no create right, the service owns these rows
	doc.insert(ignore_permissions=True)
	return doc.name


def _count_running(filters: dict) -> int:
	return frappe.db.count(MESSAGE, {**filters, "status": "running", "creation": (">", _cutoff())})


def _add_message(
	conversation: str, role: str, status: str, content: str, page: tuple[str, str] | None = None
) -> str:
	doc = frappe.get_doc(
		{
			"doctype": MESSAGE,
			"conversation": conversation,
			"role": role,
			"status": status,
			"content": content,
			"context_doctype": page[0] if page else "",
			"context_name": page[1] if page else "",
		}
	)
	# Compass User has no create right, the service owns these rows
	doc.insert(ignore_permissions=True)
	return doc.name


def start_turn(
	user: str,
	text: str,
	*,
	conversation: str | None,
	context_doctype: str | None,
	context_name: str | None,
	page_context: tuple[str, str] | None = None,
) -> TurnStart:
	# before the title and the row: the raw value is never stored
	cleaned = redact(text, current_options())
	text = cleaned.text
	if conversation is None:
		conversation = _new_conversation(text, context_doctype, context_name)
	else:
		# row lock: two parallel sends in one conversation cannot both pass the count below
		frappe.db.get_value(CONVERSATION, conversation, "name", for_update=True)
	if _count_running({"conversation": conversation}) > 0:
		reject("answer_running", "An answer is still running in this conversation.")
	if _count_running({"owner": user}) >= MAX_CONCURRENT_TURNS:
		reject("answer_running", "Too many answers are running at once.")
	user_message = _add_message(conversation, "user", "done", text, page_context)
	assistant = _add_message(conversation, "assistant", "running", "")
	frappe.db.set_value(CONVERSATION, conversation, "last_message_at", now_datetime())
	job_id = f"compass_chat:{assistant}"
	frappe.enqueue(
		"compass_ai.chat.loop.run_turn",
		queue="long",
		timeout=CHAT_JOB_TIMEOUT_S,
		job_id=job_id,
		deduplicate=True,
		enqueue_after_commit=True,
		message=assistant,
	)
	return TurnStart(conversation, user_message, assistant, job_id, tuple(sorted(cleaned.kinds)))


def load_turn(message: str) -> tuple[Document, Document]:
	msg = frappe.get_doc(MESSAGE, message)
	return msg, frappe.get_doc(CONVERSATION, msg.conversation)


def load_history(conversation: str, before: Document) -> tuple[ChatMessage, ...]:
	"""Oldest first, ends with the question (the newest user row). One query."""
	rows = frappe.get_list(
		MESSAGE,
		filters={
			"conversation": conversation,
			"status": ["in", ["done", "stopped"]],
			"creation": ["<", before.creation],
		},
		fields=["role", "content"],
		order_by="creation desc",
		limit=HISTORY_MAX_MESSAGES + 1,
	)
	rows.reverse()
	return tuple(ChatMessage(r.role, r.content) for r in rows if r.content)


def load_page_ref(conversation: str, before: Document) -> tuple[str, str] | None:
	"""Page context stored on the newest question; it is re-checked and re-read by the caller."""
	rows = frappe.get_list(
		MESSAGE,
		filters={"conversation": conversation, "role": "user", "creation": ["<", before.creation]},
		fields=["context_doctype", "context_name"],
		order_by="creation desc",
		limit=1,
	)
	if rows and rows[0].context_doctype and rows[0].context_name:
		return rows[0].context_doctype, rows[0].context_name
	return None


def save_partial(message: str, content: str) -> None:
	frappe.db.set_value(
		MESSAGE, message, "content", content[:MESSAGE_CONTENT_MAX_CHARS], update_modified=False
	)


def save_final(
	message: str,
	*,
	status: str,
	content: str,
	reasoning: str,
	error_kind: str,
	tokens_in: int,
	tokens_out: int,
	tool_calls: list[dict],
	sources: list[dict],
) -> None:
	frappe.db.set_value(
		MESSAGE,
		message,
		{
			"status": status,
			"content": content[:MESSAGE_CONTENT_MAX_CHARS],
			"reasoning": reasoning[:REASONING_MAX_CHARS],
			"error_kind": error_kind,
			"tokens_in": tokens_in,
			"tokens_out": tokens_out,
			"tool_calls": json.dumps(tool_calls),
			"sources": json.dumps(sources),
		},
	)


def mark_stale_messages() -> None:
	"""Hourly: a worker that died leaves `running` rows behind. No commit, the scheduler commits."""
	msg = frappe.qb.DocType(MESSAGE)
	(
		frappe.qb.update(msg)
		.set(msg.status, "error")
		.set(msg.error_kind, "interrupted")
		.where(msg.status == "running")
		.where(msg.creation < _cutoff())
		.run()
	)
