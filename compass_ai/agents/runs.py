"""Creating, claiming and finishing runs. No commit here: the request or the job owns the transaction."""

from __future__ import annotations

import json
from datetime import datetime

import frappe
from frappe.utils import now_datetime

from compass_ai.agents import approvals, common, events
from compass_ai.audit import emit_audit
from compass_ai.constants import CHAT_JOB_TIMEOUT_S, MESSAGE_CONTENT_MAX_CHARS

INTERRUPTED = "interrupted"


def create_run(agent: str) -> str | None:
	"""Queue one run, as the session user who must be the owner. None if the agent is busy."""
	# row lock: the scheduler and "run now" cannot both pass the check below
	frappe.db.get_value(common.AGENT, agent, "name", for_update=True)
	busy = {"agent": agent, "status": ["in", common.ACTIVE]}
	if frappe.db.get_value(common.RUN, busy, "name", for_update=True):
		return None
	doc = frappe.get_doc({"doctype": common.RUN, "agent": agent, "status": common.QUEUED})
	# no role may create runs, this service owns them
	doc.insert(ignore_permissions=True)
	frappe.db.set_value(common.AGENT, agent, "last_run_on", now_datetime(), update_modified=False)
	frappe.enqueue(
		"compass_ai.agents.runner.run_agent",
		queue="long",
		timeout=CHAT_JOB_TIMEOUT_S,
		job_id=f"compass_agent_run:{doc.name}",
		deduplicate=True,
		enqueue_after_commit=True,
		run=doc.name,
	)
	events.publish_status(doc.name, common.QUEUED)
	return doc.name


def claim(run: str) -> bool:
	"""queued to running, once: a repeated job must not run the model twice."""
	if frappe.db.get_value(common.RUN, run, "status", for_update=True) != common.QUEUED:
		return False
	frappe.db.set_value(common.RUN, run, {"status": common.RUNNING, "started_on": now_datetime()})
	emit_audit(common.AGENT_RUN_STARTED, common.RUN, run)
	events.publish_status(run, common.RUNNING)
	return True


def give_up(run: str, cutoff: datetime) -> None:
	"""End a run whose worker died. Nothing happens if it moved on since the sweep listed it."""
	row = frappe.db.get_value(common.RUN, run, ["status", "modified"], as_dict=True, for_update=True)
	if not row or row.status not in (common.QUEUED, common.RUNNING) or row.modified >= cutoff:
		return
	_end(run, common.FAILED, INTERRUPTED, {})


def finish(run: str, *, error: str, result: str, counters: dict, tool_log: list, sources: list) -> None:
	if frappe.db.get_value(common.RUN, run, "status", for_update=True) != common.RUNNING:
		return  # deleted, or given up by the sweep
	values = {
		"result": result[:MESSAGE_CONTENT_MAX_CHARS],
		"tool_log": json.dumps(tool_log),
		"sources": json.dumps(sources),
		**counters,
	}
	_end(run, common.FAILED if error else common.DONE, error, values)


def _end(run: str, status: str, error: str, values: dict) -> None:
	"""The caller holds the row lock. Open proposals win: the run waits, and `settle` picks done or failed."""
	if approvals.open_count(run):
		status = common.WAITING
	finished_on = None if status == common.WAITING else now_datetime()
	frappe.db.set_value(
		common.RUN, run, {**values, "status": status, "error": error, "finished_on": finished_on}
	)
	emit_audit(common.AGENT_RUN_FINISHED, common.RUN, run, {"status": status, "error": error})
	events.publish_status(run, status, error)
