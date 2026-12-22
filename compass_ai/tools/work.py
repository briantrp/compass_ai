"""get_my_work: the open ToDos of the user and, where the Task DocType exists, tasks assigned to the user.
Every list goes through the same gate as the record tools (per-app switch, read right, field rules)."""

from __future__ import annotations

from typing import Any, Final

import frappe
from frappe.utils import getdate, today

from compass_ai.app_access import app_records_allowed
from compass_ai.tools.records import clean_rows, names_of, open_doctype
from compass_ai.tools.schema import ToolArgError
from compass_ai.types import HandlerReturn, ToolContext

DEFAULT_LIMIT: Final = 10
FETCH_MAX: Final = 100  # sorted in Python so that rows without a due date come last
TODO_FIELDS: Final = ("description", "date", "priority", "status")
TASK_FIELDS: Final = ("subject", "status", "priority", "exp_end_date", "project")
TASK_DONE: Final = ("Completed", "Cancelled")


def _reference_ok(doctype: str, name: str, user: str) -> bool:
	try:
		return app_records_allowed(doctype) and bool(
			frappe.has_permission(doctype, "read", doc=name, user=user)
		)
	except frappe.DoesNotExistError:
		return False


def _collect(
	doctype: str, filters: list[list], wanted: tuple[str, ...], due: str, user: str, limit: int
) -> tuple[list[dict], bool] | None:
	"""None if this DocType is missing or closed for the user; it is then left out of the answer."""
	try:
		_meta, fmetas = open_doctype(doctype, user)
	except (frappe.PermissionError, frappe.DoesNotExistError, ToolArgError):
		return None
	readable = names_of(fmetas)
	shown = [f for f in wanted if f in readable]
	# a reference is the pair of both fields: if one is blocked or not readable, there is none
	extra = ["reference_type", "reference_name"] if doctype == "ToDo" else []
	if not readable.issuperset(extra):
		extra = []
	fields = ["name", *shown, *([due] if due in readable and due not in shown else []), *extra]
	rows = frappe.get_list(
		doctype, fields=fields, filters=filters, limit=FETCH_MAX, order_by="modified desc", user=user
	)
	rows.sort(key=lambda r: (r.get(due) is None, str(r.get(due) or "")))
	cleaned = clean_rows(rows[:limit], fmetas, user, doctype, frozenset(["name", *shown]))
	memo: dict[tuple[str, str], bool] = {}
	for raw, row in zip(rows, cleaned, strict=False):
		if raw.get(due):
			row["overdue"] = getdate(raw[due]) < getdate(today())
		ref_dt, ref_name = raw.get("reference_type"), raw.get("reference_name")
		if ref_dt and ref_name:
			ok = memo.setdefault((ref_dt, ref_name), _reference_ok(ref_dt, ref_name, user))
			if ok:
				row["reference"] = {"doctype": ref_dt, "name": ref_name}
	return cleaned, len(rows) > limit


def get_my_work(ctx: ToolContext, args: dict) -> HandlerReturn:
	limit = args.get("limit", DEFAULT_LIMIT)
	todos = _collect(
		"ToDo",
		[["allocated_to", "=", ctx.user], ["status", "=", "Open"]],
		TODO_FIELDS,
		"date",
		ctx.user,
		limit,
	)
	# the Task DocType belongs to ERPNext and is simply absent on other sites
	tasks = _collect(
		"Task",
		[["_assign", "like", f'%"{ctx.user}"%'], ["status", "not in", list(TASK_DONE)]],
		TASK_FIELDS,
		"exp_end_date",
		ctx.user,
		limit,
	)
	if todos is None and tasks is None:
		raise frappe.PermissionError
	data: dict[str, Any] = {}
	for key, result in (("todos", todos), ("tasks", tasks)):
		if result is not None:
			data[key], data[f"{key}_has_more"] = result
	return {"ok": True, "data": data}
