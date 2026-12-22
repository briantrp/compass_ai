"""Retention of runs and removal of a deleted user's agents. Run results hold business data."""

from __future__ import annotations

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, cint, now_datetime

from compass_ai.agents import common


def purge_runs() -> None:
	"""Daily, same switch and age as the conversations."""
	settings = frappe.get_cached_doc("Compass Settings")
	days = cint(settings.retention_days)
	if not cint(settings.enabled) or days < 1:
		return
	cutoff = add_days(now_datetime(), -days)
	frappe.db.delete(common.RUN, {"creation": ("<", cutoff), "status": ("in", (common.DONE, common.FAILED))})


def delete_user_data(doc: Document, method: str | None = None) -> None:
	"""User.on_trash. Part of the deletion transaction: no commit, no except."""
	agents = frappe.get_all(common.AGENT, filters={"owner": doc.name}, pluck="name")
	if agents:
		frappe.db.delete("Compass Agent Tool", {"parenttype": common.AGENT, "parent": ("in", agents)})
		frappe.db.delete(common.RUN, {"agent": ("in", agents)})
		frappe.db.delete(common.AGENT, {"name": ("in", agents)})
