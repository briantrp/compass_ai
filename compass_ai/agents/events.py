"""Realtime event of a run. It carries names and codes only: the result is read through the API."""

from __future__ import annotations

import frappe
from frappe.realtime import get_user_room

from compass_ai.agents import common

EVENT = "compass_ai:agent_run"


def publish_status(run: str, status: str, error: str = "") -> None:
	"""Tell the owner of the run, and nobody else, after the commit. A rolled back change sends nothing."""
	row = frappe.db.get_value(common.RUN, run, ["owner", "agent"], as_dict=True)
	if not row or not row.owner:
		return  # without a user Frappe would send to everybody
	payload = {"run": run, "agent": row.agent, "status": status, "error": error}
	# the room is explicit: with `user` alone a task id of the caller would win over the user
	frappe.publish_realtime(
		event=EVENT, message=payload, room=get_user_room(row.owner), user=row.owner, after_commit=True
	)
