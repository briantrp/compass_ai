"""The link between a run and its proposals (Compass Action, owned by compass_ai.actions)."""

from __future__ import annotations

import frappe
from frappe.utils import now_datetime

from compass_ai.agents import common, events
from compass_ai.audit import emit_audit


def open_count(run: str) -> int:
	"""Proposals nobody decided yet. An expired pending one no longer counts."""
	pending = {"agent_run": run, "status": "pending", "expires_on": [">", now_datetime()]}
	return frappe.db.count(common.ACTION, pending) + frappe.db.count(
		common.ACTION, {"agent_run": run, "status": "approved"}
	)


def settle(run: str) -> None:
	"""A waiting run with nothing left to decide is over. Failed if the model part had failed."""
	row = frappe.db.get_value(common.RUN, run, ["status", "error"], as_dict=True, for_update=True)
	if not row or row.status != common.WAITING or open_count(run):
		return
	status = common.FAILED if row.error else common.DONE
	frappe.db.set_value(common.RUN, run, {"status": status, "finished_on": now_datetime()})
	emit_audit(common.AGENT_RUN_FINISHED, common.RUN, run, {"status": status, "error": row.error or ""})
	events.publish_status(run, status, row.error or "")


def on_action_decided(action: dict) -> None:
	"""Hook compass_action_decided."""
	run = action.get("agent_run") if isinstance(action, dict) else None
	if run:
		settle(run)
