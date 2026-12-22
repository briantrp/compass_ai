"""Names shared by the agent modules, and the user switch of the background jobs."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta

import frappe

AGENT = "Compass Agent"
RUN = "Compass Agent Run"
ACTION = "Compass Action"

QUEUED = "queued"
RUNNING = "running"
WAITING = "waiting_approval"
DONE = "done"
FAILED = "failed"
# a run in one of these states blocks the next one: otherwise an unanswered proposal is made again
ACTIVE = (QUEUED, RUNNING, WAITING)

INTERVALS = {"hourly": timedelta(hours=1), "daily": timedelta(days=1), "weekly": timedelta(weeks=1)}
INSTRUCTIONS_MAX_CHARS = 8_000
DUE_PER_TICK = 50

AGENT_CREATED = "AGENT_CREATED"
AGENT_CHANGED = "AGENT_CHANGED"
AGENT_DELETED = "AGENT_DELETED"
AGENT_STOPPED = "AGENT_STOPPED"
AGENT_RUN_STARTED = "AGENT_RUN_STARTED"
AGENT_RUN_FINISHED = "AGENT_RUN_FINISHED"


def next_run(previous: datetime | None, now: datetime, schedule: str) -> datetime:
	"""The next slot after `now` on the grid of `previous`: no drift, and missed slots are not caught up."""
	step = INTERVALS[schedule]
	if previous is None or previous > now:
		return previous or now + step
	return previous + step * ((now - previous) // step + 1)


@contextmanager
def as_owner(user: str) -> Iterator[None]:
	"""Background jobs only. No switch if the session already is the user (set_user drops request data)."""
	previous = frappe.session.user
	if previous == user:
		yield
		return
	frappe.set_user(user)
	try:
		yield
	finally:
		frappe.set_user(previous)
