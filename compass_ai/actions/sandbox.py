"""Run code of a controller and keep nothing of it.

A savepoint only undoes rows. Jobs, realtime events and callbacks wait in memory for the next commit
and would run although nothing was approved. What this cannot catch: a call to another system, or a
job enqueued without waiting for the commit."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import frappe

SAVEPOINT = "compass_sandbox"


def _queues() -> tuple:
	db = frappe.db
	return db.before_commit, db.after_commit, db.before_rollback, db.after_rollback


def _length(name: str) -> int | None:
	value = getattr(frappe.local, name, None)
	return None if value is None else len(value)


def _cut_local(name: str, length: int | None) -> None:
	if length is not None:
		del getattr(frappe.local, name)[length:]
	elif hasattr(frappe.local, name):
		# its flush callback was dropped with the queue: without the attribute it registers again
		delattr(frappe.local, name)


def _discard(lengths: list[int], logs: dict[str, int | None]) -> None:
	for queue, length in zip(_queues(), lengths, strict=True):
		while len(queue) > length:
			queue._functions.pop()
	for name, length in logs.items():
		_cut_local(name, length)


@contextmanager
def nothing_kept() -> Iterator[None]:
	"""Database changes are rolled back, queued work is dropped, commit and rollback do nothing."""
	lengths = [len(queue) for queue in _queues()]
	logs = {name: _length(name) for name in ("_realtime_log", "_webhook_queue")}
	muted = frappe.flags.mute_emails
	frappe.db.savepoint(SAVEPOINT)
	frappe.db._disable_transaction_control += 1
	frappe.flags.mute_emails = True
	try:
		yield
	finally:
		frappe.flags.mute_emails = muted
		frappe.db._disable_transaction_control -= 1
		frappe.db.rollback(save_point=SAVEPOINT)
		_discard(lengths, logs)
		frappe.clear_messages()
