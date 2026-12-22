"""The built-in audit sink: stores events as `Compass Audit Event`, lists them and purges old ones.

`record` is registered in the hook `compass_audit_sinks`. `purge` is a daily system job.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

import frappe
from frappe.utils import CallbackManager, add_days, cint, get_datetime, getdate, now_datetime

from compass_ai.api.guards import clamp_page
from compass_ai.audit import SETTINGS, AuditEvent

DOCTYPE = "Compass Audit Event"
PAGE_DEFAULT = 50
PAGE_MAX = 100
DATA_MAX_CHARS = 140  # length of a Data column


@dataclass(frozen=True, slots=True)
class AuditQuery:
	"""Filters of the admin page. An empty string means "not filtered"."""

	action: str = ""
	user: str = ""
	entity: str = ""  # part of the entity type or of its id
	from_date: str = ""  # YYYY-MM-DD, inclusive
	to_date: str = ""  # YYYY-MM-DD, inclusive


def record(event: AuditEvent) -> None:
	"""Sink: runs after the commit of the action, so it has to commit its own row."""
	pending = frappe.db.after_commit
	# commit() runs the queued callbacks. Without a fresh queue each further event of the same
	# transaction would run nested inside this one and a large save could exhaust the stack.
	frappe.db.after_commit = CallbackManager()
	try:
		doc = frappe.get_doc(_row(event))
		doc.flags.from_audit_sink = True
		# our own log, fixed fields: nobody has the create right, so no user could write it otherwise
		doc.insert(ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
	finally:
		frappe.db.after_commit = pending


def _row(event: AuditEvent) -> dict[str, object]:
	return {
		"doctype": DOCTYPE,
		"action": event.action[:DATA_MAX_CHARS],
		"entity": event.entity[:DATA_MAX_CHARS],
		"entity_id": event.entity_id[:DATA_MAX_CHARS],
		"user": event.user[:DATA_MAX_CHARS],
		"timestamp": get_datetime(event.timestamp),
		"details": json.dumps(event.details, sort_keys=True, default=str),
	}


def list_events(query: AuditQuery, start: int = 0, page_length: int = PAGE_DEFAULT) -> dict:
	"""One page, newest first. `get_list` enforces the read right of the DocType."""
	offset, limit = clamp_page(start, page_length, PAGE_DEFAULT, PAGE_MAX)
	filters: list[list] = []
	if query.action:
		filters.append(["action", "=", query.action])
	if query.user:
		filters.append(["user", "like", f"%{query.user}%"])
	if query.from_date:
		filters.append(["timestamp", ">=", getdate(query.from_date)])
	if query.to_date:
		filters.append(["timestamp", "<", add_days(getdate(query.to_date), 1)])
	or_filters = []
	if query.entity:
		like = f"%{query.entity}%"
		or_filters = [["entity", "like", like], ["entity_id", "like", like]]
	rows = frappe.get_list(
		DOCTYPE,
		fields=["name", "action", "entity", "entity_id", "user", "timestamp", "details"],
		filters=filters,
		or_filters=or_filters,
		order_by="timestamp desc, name desc",
		offset=offset,
		limit=limit + 1,  # one more row tells whether there is a next page
	)
	items = [_item(row) for row in rows[:limit]]
	return {"items": items, "has_more": len(rows) > limit}


def _item(row: dict) -> dict:
	details = row.details
	return {
		"name": row.name,
		"action": row.action,
		"entity": row.entity,
		"entity_id": row.entity_id,
		"user": row.user,
		"timestamp": str(row.timestamp),
		"details": json.loads(details) if isinstance(details, str) and details else details or {},
	}


def purge() -> int:
	"""Daily job. Deletes events older than the retention, also while Compass is switched off.
	Returns the number of deleted events."""
	days = cint(frappe.db.get_single_value(SETTINGS, "audit_retention_days"))
	if days < 1:  # a missing value must never delete the whole log
		return 0
	old = {"timestamp": ("<", add_days(now_datetime(), -days))}
	count = frappe.db.count(DOCTYPE, old)
	if count:
		# query delete: the controller refuses delete_doc on purpose
		frappe.db.delete(DOCTYPE, old)
	frappe.logger("compass_ai").info("audit retention deleted=%s", count)
	return count
