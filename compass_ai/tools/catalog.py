"""list_doctypes and describe_doctype: let the model look up structure instead of guessing names.
Both answer only for DocTypes the user may read and the admin opened for Kai (per-app records switch)."""

from __future__ import annotations

from typing import Any, Final

import frappe
from frappe import _

from compass_ai import app_access
from compass_ai.app_access import app_of_doctype, app_records_allowed, decide
from compass_ai.constants import DESCRIBE_MAX_SELECT_VALUES, TOOL_RESULT_MAX_ROWS
from compass_ai.field_access import readable_fields
from compass_ai.tools import texttable
from compass_ai.tools.records import BLOCKED_PREFIXES, open_doctype
from compass_ai.types import HandlerReturn, ToolContext

DESCRIPTION_MAX_CHARS: Final = 160
FIELD_CELL_MAX_CHARS: Final = 120
EMPTY_NOTE: Final = (
	"No readable DocType matches. It may not exist or may not be available to this user. "
	"Try at most one other keyword, then tell the user you found nothing."
)
COLUMNS_MAX: Final = 12
STATUS_FIELDS: Final = ("status", "workflow_state")


def _candidates() -> list[str]:
	"""DocTypes the user may read at all, from Frappe's own permission map (no get_all)."""
	return [d for d in frappe.get_user().get_can_read() if not d.startswith(BLOCKED_PREFIXES)]


def _metadata(names: list[str]) -> list[Any]:
	"""Static schema facts of DocTypes the permission map already named. No user data is read."""
	table = frappe.qb.DocType("DocType")
	return (
		frappe.qb.from_(table)
		.select(table.name, table.module, table.description, table.istable, table.issingle, table.is_virtual)
		.where(table.name.isin(names))
		.run(as_dict=True)
	)


def _matches(row: Any, keyword: str, module: str) -> bool:
	if module and module.lower() != str(row.module).lower():
		return False
	if not keyword:
		return True
	haystack = f"{row.name} {_(row.name)} {row.description or ''}".lower()
	return all(word in haystack for word in keyword.lower().split())


def list_doctypes(ctx: ToolContext, args: dict) -> HandlerReturn:
	keyword, module = args.get("keyword", ""), args.get("module", "")
	limit = args.get("limit", TOOL_RESULT_MAX_ROWS)
	allowed_apps = app_access.records_apps()
	module_ok: dict[str, bool] = {}
	rows = []
	for row in _metadata(_candidates()):
		if row.istable or row.issingle or row.is_virtual or not _matches(row, keyword, module):
			continue
		if row.module not in module_ok:
			module_ok[row.module] = _module_open(row.name, allowed_apps)
		if module_ok[row.module]:
			rows.append(row)
	# an exact or prefix hit first, so "customer" shows Customer before Customer Group
	needle = keyword.lower()
	rows.sort(key=lambda r: (not r.name.lower().startswith(needle), r.name))
	out = [
		{
			"doctype": r.name,
			"label": _(r.name),
			"module": r.module,
			"description": (r.description or "")[:DESCRIPTION_MAX_CHARS],
		}
		for r in rows[:limit]
		if frappe.has_permission(r.name, "read", user=ctx.user)
	]
	data: dict[str, Any] = {"doctypes": out, "total": len(rows), "has_more": len(rows) > limit}
	if not out:
		# closed apps and missing rights look the same here, so the model must stop guessing
		data["note"] = EMPTY_NOTE
	return {"ok": True, "data": data}


def _module_open(doctype: str, allowed_apps: frozenset[str]) -> bool:
	return decide(app_of_doctype(doctype), allowed_apps)


def _field_line(f, df) -> list[str]:
	options = ""
	if f.fieldtype == "Link" and f.options and app_records_allowed(f.options):
		options = f.options
	elif f.fieldtype == "Dynamic Link":
		options = f"type in {f.options}"
	elif f.fieldtype == "Select" and f.options:
		values = [v for v in f.options.split("\n") if v][:DESCRIBE_MAX_SELECT_VALUES]
		options = "/".join(values)
	return [f.fieldname, f.label, f.fieldtype, options, "yes" if df.reqd else ""]


def _columns(parent: str, table, user: str) -> str:
	"""The required and listed columns of a child table, enough to propose rows."""
	child = frappe.get_meta(table.options)
	lines = []
	for f in readable_fields(table.options, user, parenttype=parent):
		df = child.get_field(f.fieldname)
		if df.read_only or not (df.reqd or df.in_list_view):
			continue
		lines.append(f"{f.fieldname} ({f.fieldtype}{', required' if df.reqd else ''})")
	return ", ".join(lines[:COLUMNS_MAX])


def describe_doctype(ctx: ToolContext, args: dict) -> HandlerReturn:
	doctype = args["doctype"]
	meta, fmetas = open_doctype(doctype, ctx.user)
	query = args.get("query", "").lower()
	scalar = [f for f in fmetas if f.fieldtype != "Table"]
	names = {f.fieldname for f in scalar}
	picked = [f for f in scalar if query in f"{f.fieldname} {f.label}".lower()]
	lines = [_field_line(f, meta.get_field(f.fieldname)) for f in picked]
	text, shown = texttable.render(
		["field", "label", "type", "options", "required"], lines, FIELD_CELL_MAX_CHARS
	)
	status = next((s for s in STATUS_FIELDS if s in names), None)
	data: dict[str, Any] = {
		"doctype": doctype,
		"module": meta.module,
		"title_field": meta.title_field if meta.title_field in names else None,
		"status_field": status,
		"submittable": bool(meta.is_submittable),
		"child_tables": [
			{
				"field": f.fieldname,
				"label": f.label,
				"doctype": f.options,
				"columns": _columns(doctype, f, ctx.user),
			}
			for f in fmetas
			if f.fieldtype == "Table" and f.options
		],
		"fields": text,
		"fields_shown": shown,
		"fields_total": len(picked),
	}
	if shown < len(picked):
		data["note"] = "More fields exist. Repeat with a query word to find them."
	return {"ok": True, "data": data}
