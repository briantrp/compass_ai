"""Rows of `Compass Action`. Only this module writes them; the controller refuses every other path."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Final

import frappe
from frappe.utils import add_days, get_datetime, now_datetime

from compass_ai.actions import rows, targets
from compass_ai.actions.plans import Plan

DOCTYPE: Final = "Compass Action"
EXPIRY_DAYS: Final = 7
LIST_MAX: Final = 100
WRITE_FLAG: Final = "compass_action_write"


@contextmanager
def writing() -> Iterator[None]:
	# frappe.flags cannot be set from request data
	previous = frappe.flags.get(WRITE_FLAG)
	frappe.flags[WRITE_FLAG] = True
	try:
		yield
	finally:
		frappe.flags[WRITE_FLAG] = previous


def _values(plan: Plan) -> dict:
	return {
		"reference_doctype": plan.doctype,
		"reference_name": plan.name,
		"payload": json.dumps(plan.payload),
		"preview": json.dumps({"changes": plan.changes, "text": plan.text}, default=str),
		"doc_modified": plan.modified,
	}


def insert(tool: str, plan: Plan, *, conversation: str, message: str, agent_run: str) -> str:
	doc = frappe.get_doc(
		{
			"doctype": DOCTYPE,
			"tool": tool,
			"status": "pending",
			"conversation": conversation,
			"message": message,
			"agent_run": agent_run,
			"expires_on": add_days(now_datetime(), EXPIRY_DAYS),
			**_values(plan),
		}
	)
	with writing():
		# our own bookkeeping row, not a business document; no role may create it
		doc.insert(ignore_permissions=True)
	return doc.name


def find_pending(tool: str, plan: Plan, *, message: str, agent_run: str) -> str | None:
	"""A model that repeats a call gets the same proposal, not a second one."""
	return frappe.db.get_value(
		DOCTYPE,
		{
			"owner": frappe.session.user,
			"tool": tool,
			"status": "pending",
			"message": message,
			"agent_run": agent_run,
			"payload": json.dumps(plan.payload),
		},
		"name",
	)


def lock_own(name: str):
	"""The row, locked until the transaction ends. Missing and foreign give the same error."""
	row = frappe.db.get_value(DOCTYPE, name, "*", as_dict=True, for_update=True)
	if row is None or row.owner != frappe.session.user:
		raise frappe.PermissionError
	return row


def get_own(name: str):
	row = frappe.db.get_value(DOCTYPE, name, "*", as_dict=True)
	if row is None or row.owner != frappe.session.user:
		raise frappe.PermissionError
	return row


def update(name: str, **values) -> None:
	doc = frappe.get_doc(DOCTYPE, name)
	doc.update(values)
	with writing():
		doc.save(ignore_permissions=True)  # our own bookkeeping row, see insert


def update_plan(name: str, plan: Plan) -> None:
	update(name, **_values(plan))


def is_overdue(row) -> bool:
	return row.status == "pending" and get_datetime(row.expires_on) < now_datetime()


def _visible_preview(row) -> tuple[list[dict], str]:
	"""The stored preview holds document values: show only what the owner may still read."""
	preview = json.loads(row.preview or "{}")
	try:
		targets.require_app_records(row.reference_doctype)
		if row.reference_name:
			targets.load(row.reference_doctype, row.reference_name, "read")
		else:
			frappe.has_permission(row.reference_doctype, "read", throw=True)
		readable = targets.readable_names(row.reference_doctype, row.owner)
	except (frappe.PermissionError, frappe.DoesNotExistError):
		frappe.clear_last_message()
		return [], ""
	changes = [c for c in preview.get("changes", []) if c["fieldname"] in readable]
	doctype, owner = row.reference_doctype, row.owner
	changes = [rows.visible(c, doctype, owner) if c.get("fieldtype") == "Table" else c for c in changes]
	return changes, preview.get("text", "")


def present(row) -> dict:
	"""The action dict of the API, the realtime event and the hook. Call as the owner."""
	changes, text = _visible_preview(row)
	return {
		"name": row.name,
		"tool": row.tool,
		"status": "expired" if is_overdue(row) else row.status,
		"reference_doctype": row.reference_doctype,
		"reference_name": row.reference_name or "",
		"changes": changes,
		"text": text,
		"error": row.error or "",
		"created": str(row.creation),
		"expires_on": str(row.expires_on),
		"message": row.message or "",
		"agent_run": row.agent_run or "",
	}
