"""Retention: daily purge of old conversations, deletion of a user's data, stale answers.

`run` and `mark_stale_messages` are system jobs (query builder, no model calls, no permission checks).
`delete_user_data` runs inside the transaction of the user deletion and must not commit or swallow errors.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import datetime

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, add_to_date, cint, now_datetime, nowdate
from pypika.terms import ExistsCriterion

from compass_ai.constants import STALE_MESSAGE_S

RETENTION_BATCH = 200
RETENTION_MAX_PER_RUN = 5000
USAGE_RETENTION_DAYS = 400
STOP_KEY_TTL_S = 300

CONVERSATION = "Compass Conversation"
MESSAGE = "Compass Message"
ACTION = "Compass Action"


def run() -> int:
	"""Daily job. Returns the number of deleted conversations."""
	if not cint(frappe.db.get_single_value("Compass Settings", "enabled")):
		return 0
	days = cint(frappe.db.get_single_value("Compass Settings", "retention_days"))
	if days < 1:
		return 0
	cutoff = add_days(now_datetime(), -days)
	deleted = 0
	while deleted < RETENTION_MAX_PER_RUN:
		names = _select_batch(cutoff, min(RETENTION_BATCH, RETENTION_MAX_PER_RUN - deleted))
		if not names:
			break
		_delete_conversations(names)
		# Job: release the row locks per batch; an abort loses at most one batch, the next run continues.
		frappe.db.commit()  # nosemgrep
		deleted += len(names)
	# proposals of agent runs belong to no conversation; open ones expire first
	frappe.db.delete(ACTION, {"creation": ("<", cutoff), "status": ("!=", "pending")})
	frappe.db.delete("Compass Usage Day", {"date": ("<", add_days(nowdate(), -USAGE_RETENTION_DAYS))})
	frappe.db.commit()  # nosemgrep
	frappe.logger("compass_ai").info("retention deleted=%s", deleted)
	return deleted


def _select_batch(cutoff: datetime, limit: int) -> list[str]:
	"""Old conversations without a running answer. The exclusion is part of the query so that a
	batch of skipped conversations cannot be selected again and again."""
	conv, msg = frappe.qb.DocType(CONVERSATION), frappe.qb.DocType(MESSAGE)
	old = (conv.last_message_at < cutoff) | (conv.last_message_at.isnull() & (conv.creation < cutoff))
	running = (
		frappe.qb.from_(msg)
		.select(1)
		.where((msg.conversation == conv.name) & (msg.role == "assistant") & (msg.status == "running"))
	)
	rows = (
		frappe.qb.from_(conv)
		.select(conv.name)
		.where(old & ~ExistsCriterion(running))
		.orderby(conv.creation)
		.limit(limit)
		.for_update()
		.run()
	)
	return [r[0] for r in rows]


def _delete_conversations(names: Sequence[str]) -> None:
	"""Messages first, then conversations: an abort never leaves orphaned messages."""
	if not names:
		return
	frappe.db.delete(ACTION, {"conversation": ("in", list(names))})
	frappe.db.delete(MESSAGE, {"conversation": ("in", list(names))})
	frappe.db.delete(CONVERSATION, {"name": ("in", list(names))})


def delete_user_data(doc: Document, method: str | None = None) -> None:
	"""User.on_trash: remove the user's conversations, messages and usage rows.
	No commit (part of the deletion transaction) and no except: a failure must abort the deletion."""
	conv, msg = frappe.qb.DocType(CONVERSATION), frappe.qb.DocType(MESSAGE)
	names = [r[0] for r in frappe.qb.from_(conv).select(conv.name).where(conv.owner == doc.name).run()]
	for chunk in _chunks(names, RETENTION_BATCH):
		running = (
			frappe.qb.from_(msg)
			.select(msg.name)
			.where(msg.conversation.isin(chunk) & (msg.role == "assistant") & (msg.status == "running"))
			.run()
		)
		for (message,) in running:
			# A live worker stops at the next check instead of writing into deleted rows (design 5.9).
			frappe.cache.set_value(f"compass:stop:{message}", 1, expires_in_sec=STOP_KEY_TTL_S)
		_delete_conversations(chunk)
	frappe.db.delete(ACTION, {"owner": doc.name})  # proposals of agent runs
	# Sum rows (user = '') stay: they hold no personal data.
	frappe.db.delete("Compass Usage Day", {"user": doc.name})


def mark_stale_messages() -> int:
	"""Running answers older than STALE_MESSAGE_S belong to a dead worker: mark them as errors."""
	msg = frappe.qb.DocType(MESSAGE)
	now = now_datetime()
	stale = add_to_date(now, seconds=-STALE_MESSAGE_S)
	(
		frappe.qb.update(msg)
		.set(msg.status, "error")
		.set(msg.error_kind, "interrupted")
		.set(msg.modified, now)  # realtime clients must see the change once
		.where((msg.role == "assistant") & (msg.status == "running") & (msg.creation < stale))
		.run()
	)
	return cint(frappe.db.sql("SELECT ROW_COUNT()")[0][0])


def _chunks(items: Sequence[str], size: int) -> Iterator[Sequence[str]]:
	for i in range(0, len(items), size):
		yield items[i : i + size]
