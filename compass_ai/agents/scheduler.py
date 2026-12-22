"""Scheduler tick: end dead and decided runs, then queue the agents that are due.

System job: it reads all agents. Everything done for one agent runs as its owner."""

from __future__ import annotations

import frappe
from frappe.utils import add_to_date, get_datetime, now_datetime

from compass_ai import providers
from compass_ai.agents import approvals, common, eligibility, runs
from compass_ai.constants import STALE_MESSAGE_S


def tick() -> None:
	"""Idempotent and bounded. One commit per agent, so that one failure stops no other agent."""
	_give_up_stale()
	for run in frappe.get_all(common.RUN, filters={"status": common.WAITING}, pluck="name", limit=500):
		approvals.settle(run)
	# job code: see above
	frappe.db.commit()
	if providers.ai_state().kind != "active":
		return
	for name in _due():
		try:
			start_due(name)
			frappe.db.commit()
		except Exception as exc:  # job boundary
			frappe.db.rollback()
			frappe.logger("compass_ai").error("agent not started: %s %s", name, type(exc).__name__)


def _due() -> list[str]:
	agent = frappe.qb.DocType(common.AGENT)
	query = (
		frappe.qb.from_(agent)
		.select(agent.name)
		.where(agent.enabled == 1)
		.where(agent.next_run_on.isnull() | (agent.next_run_on <= now_datetime()))
		.orderby(agent.next_run_on)
		.limit(common.DUE_PER_TICK)
	)
	return query.run(pluck=True)


def start_due(name: str) -> str | None:
	"""Returns the new run, or None if the agent was stopped or is still busy."""
	row = frappe.db.get_value(common.AGENT, name, ["owner", "schedule", "next_run_on"], as_dict=True)
	reason = eligibility.stop_reason(row.owner)
	if reason:
		eligibility.stop_agent(name, reason)
		return None
	previous = get_datetime(row.next_run_on) if row.next_run_on else None
	slot = common.next_run(previous, now_datetime(), row.schedule)
	frappe.db.set_value(common.AGENT, name, "next_run_on", slot, update_modified=False)
	with common.as_owner(row.owner):
		return runs.create_run(name)


def _give_up_stale() -> None:
	"""A worker that died leaves a run that would block its agent for ever."""
	cutoff = add_to_date(now_datetime(), seconds=-STALE_MESSAGE_S)
	filters = {"status": ["in", (common.QUEUED, common.RUNNING)], "modified": ["<", cutoff]}
	for run in frappe.get_all(common.RUN, filters=filters, pluck="name", limit=500):
		runs.give_up(run, cutoff)
		# job code: frees the row lock, and the next run is read as it is now and not as it was listed
		frappe.db.commit()
