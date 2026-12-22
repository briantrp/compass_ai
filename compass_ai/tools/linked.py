"""get_linked_documents: documents that point at one document (the Links tab of the form).

Frappe's own `get_linked_docs` counts with get_all and reports how many documents are hidden, which
would tell the user that something exists. This tool reads only through get_list as the user, skips
DocTypes the user or the app switch closes, and uses only link fields the user may read."""

from __future__ import annotations

from typing import Any, Final

import frappe
from frappe.desk.form.linked_with import get_linked_doctypes

from compass_ai import field_access
from compass_ai.app_access import app_records_allowed
from compass_ai.constants import LINKED_MAX_DOCTYPES_SCANNED, TOOL_RESULT_MAX_ROWS
from compass_ai.tools.records import BLOCKED_PREFIXES, clean_rows, names_of, open_doctype
from compass_ai.types import HandlerReturn, ToolContext

PER_DOCTYPE: Final = 5
STATUS_FIELDS: Final = ("status", "workflow_state")
STATUS_LABELS: Final = {0: "Draft", 1: "Submitted", 2: "Cancelled"}


def _as_list(value: object) -> list[str]:
	if isinstance(value, str):
		return [value]
	return [v for v in value or [] if isinstance(v, str)] if isinstance(value, list | tuple) else []


def _table_blocked(parent: str, child: str, user: str) -> bool:
	"""A blocked table field closes its rows. A filter on the child DocType cannot tell two tables of
	the same kind apart, so one blocked table is enough."""
	closed = field_access.blocks(user)
	tables = frappe.get_meta(parent).get_table_fields()
	return any(df.options == child and (parent, df.fieldname) in closed for df in tables)


def _link_filters(
	linked: str, info: dict, doctype: str, name: str, user: str
) -> tuple[list[list], list[list]] | None:
	"""(filters, or_filters) built only from fields the user may read, or None."""
	if info.get("get_parent"):
		return None
	if info.get("child_doctype"):
		links = info.get("child_links") or [
			{"child_doctype": info["child_doctype"], "fieldname": _as_list(info.get("fieldname"))}
		]
	else:
		links = [{"child_doctype": linked, "fieldname": _as_list(info.get("fieldname"))}]
	or_filters: list[list] = []
	filters: list[list] = []
	for link in links:
		holder = link["child_doctype"]
		parent = linked if holder != linked else None
		if parent and _table_blocked(parent, holder, user):
			continue
		readable = names_of(field_access.readable_fields(holder, user, parenttype=parent))
		or_filters += [[holder, f, "=", name] for f in _as_list(link.get("fieldname")) if f in readable]
		dynamic = info.get("doctype_fieldname")
		# without the type column a name match would list documents that link something else
		if dynamic and dynamic not in readable:
			return None
		if dynamic and or_filters:
			filters.append([holder, dynamic, "=", doctype])
	return (filters, or_filters) if or_filters else None


def _openable(linked: str, user: str) -> bool:
	if linked.startswith(BLOCKED_PREFIXES):
		return False
	try:
		meta = frappe.get_meta(linked)
		if meta.issingle or meta.istable or meta.is_virtual or not app_records_allowed(linked):
			return False
		return bool(frappe.has_permission(linked, "read", user=user))
	except frappe.DoesNotExistError:
		return False


def _rows(linked: str, filters: list, or_filters: list, user: str) -> list[dict]:
	meta = frappe.get_meta(linked)
	fmetas = field_access.readable_fields(linked, user)
	readable = names_of(fmetas)
	shown = {n for n in (meta.title_field, *STATUS_FIELDS) if n and n in readable} | {"name"}
	rows = frappe.get_list(
		linked,
		fields=["name", "docstatus", *sorted(shown)],
		filters=filters,
		or_filters=or_filters,
		distinct=True,
		order_by="modified desc",
		limit=PER_DOCTYPE + 1,
		user=user,
	)
	cleaned = clean_rows(rows[:PER_DOCTYPE], fmetas, user, linked, frozenset(shown))
	title_field = meta.title_field if meta.title_field in shown else None
	status_field = next((s for s in STATUS_FIELDS if s in shown), None)
	out = []
	for raw, row in zip(rows, cleaned, strict=False):
		status = row.get(status_field, "") if status_field else ""
		if not status and meta.is_submittable:
			status = STATUS_LABELS.get(raw.get("docstatus"), "")
		out.append(
			{
				"doctype": linked,
				"name": row["name"],
				"title": row.get(title_field, row["name"]) if title_field else row["name"],
				"status": status,
			}
		)
	if out and len(rows) > PER_DOCTYPE:
		out[-1]["more_of_this_doctype"] = True
	return out


def get_linked_documents(ctx: ToolContext, args: dict) -> HandlerReturn:
	doctype, name = args["doctype"], args["name"]
	open_doctype(doctype, ctx.user)
	frappe.has_permission(doctype, "read", doc=name, user=ctx.user, throw=True)
	limit = args.get("limit", TOOL_RESULT_MAX_ROWS)
	only = args.get("linked_doctype")
	found: list[dict] = []
	scanned, has_more = 0, False
	infos: dict[str, Any] = get_linked_doctypes(doctype)
	for linked in sorted(infos):
		if only and linked != only:
			continue
		if scanned >= LINKED_MAX_DOCTYPES_SCANNED or len(found) >= limit:
			has_more = True
			break
		if not _openable(linked, ctx.user):
			continue
		built = _link_filters(linked, infos[linked], doctype, name, ctx.user)
		if built is None:
			continue
		scanned += 1
		found += _rows(linked, *built, ctx.user)
	has_more = has_more or len(found) > limit
	data = {"doctype": doctype, "name": name, "linked": found[:limit], "has_more": has_more}
	return {"ok": True, "data": data}
