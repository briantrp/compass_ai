"""list_reports and run_report.

Which reports may run (decision, see docs/guides/tools.md):
- Report Builder reports: yes. They are a saved list view of one DocType and run through get_list.
- Standard Query and Script reports (is_standard = Yes, code shipped by an app): yes.
- Custom Reports: yes when the report they refine is itself allowed.
- Query and Script reports that live only in the database (is_standard = No): never. A user with the
  Report Manager role can write their code, and running it for another user is a code path the model
  must not be able to trigger.
- Prepared (background) reports: no, they do not answer in one request.
The report right is checked as Frappe does it for the desk, and the per-app switch applies to the
DocType the report is about. A Query or Script report on a DocType with a blocked or restricted field
does not run, and a column named like a blocked field of any other DocType is dropped."""

from __future__ import annotations

import json
from typing import Any, Final

import frappe
from frappe.desk.query_report import get_report_doc, run
from frappe.utils.formatters import format_value

from compass_ai import field_access
from compass_ai.app_access import app_records_allowed, require_app_records
from compass_ai.constants import (
	REPORT_CELL_MAX_CHARS,
	REPORT_MAX_COLUMNS,
	REPORT_MAX_ROWS,
	TOOL_RESULT_MAX_ROWS,
)
from compass_ai.tools import texttable
from compass_ai.tools.records import (
	FILTER_OPS,
	FieldNotAvailable,
	build_filters,
	clean_rows,
	field_error,
	names_of,
	pick_fields,
)
from compass_ai.tools.schema import ToolArgError
from compass_ai.types import HandlerReturn, ToolContext
from compass_ai.value_format import amount_text, currency_source, own_currency

CANDIDATES_MAX: Final = 300
BUILDER: Final = "Report Builder"
STANDARD_TYPES: Final = ("Query Report", "Script Report")
NUMBER_TYPES: Final = frozenset({"Currency", "Float", "Percent", "Int", "Date", "Datetime"})
SKIP_COLUMN_TYPES: Final = frozenset({"Password", "HTML", "Button", "Attach", "Attach Image", "Code"})
RAW_BUDGET: Final = 2_500
MAIN_BUDGET: Final = 4_000


def runnable(doc) -> bool:
	"""`doc` comes from get_report_doc: for a Custom Report it already is the report it refines."""
	if doc.get("prepared_report"):
		return False
	if doc.report_type == BUILDER:
		return True
	return doc.report_type in STANDARD_TYPES and doc.is_standard == "Yes"


def _restricted(doc, user: str) -> bool:
	"""A query or script report can alias or compute from any column of its DocType, so dropping
	columns by name is not enough there: with a blocked or restricted field on the DocType or one of
	its child tables the report does not run at all."""
	if doc.report_type == BUILDER:
		return False
	closed = {dt for dt, _fieldname in field_access.blocks(user)}
	if not closed:
		return False
	tables = frappe.get_meta(doc.ref_doctype).get_table_fields()
	return not closed.isdisjoint((doc.ref_doctype, *(df.options for df in tables)))


def _usable(name: str, user: str) -> Any | None:
	try:
		doc = get_report_doc(name)
	except (frappe.PermissionError, frappe.DoesNotExistError, frappe.ValidationError):
		return None
	if not doc.ref_doctype or not runnable(doc) or not app_records_allowed(doc.ref_doctype):
		return None
	if _restricted(doc, user):
		return None
	return doc


def list_reports(ctx: ToolContext, args: dict) -> HandlerReturn:
	keyword = args.get("keyword", "").lower()
	module = args.get("module", "").lower()
	limit = args.get("limit", TOOL_RESULT_MAX_ROWS)
	# get_all on the report list only: reading a report is decided by get_report_doc, as in the desk
	rows = frappe.get_all(
		"Report",
		filters={"disabled": 0},
		fields=["name", "report_type", "ref_doctype", "module"],
		order_by="name asc",
		limit=CANDIDATES_MAX,
	)
	found = []
	for row in rows:
		hay = f"{row.name} {row.ref_doctype or ''}".lower()
		if (keyword and keyword not in hay) or (module and module != str(row.module).lower()):
			continue
		if _usable(row.name, ctx.user) is None:
			continue
		found.append({"report": row.name, "type": row.report_type, "doctype": row.ref_doctype})
		if len(found) > limit:
			break
	return {"ok": True, "data": {"reports": found[:limit], "has_more": len(found) > limit}}


def _scalar_filters(raw: dict) -> dict:
	if not isinstance(raw, dict) or len(raw) > REPORT_MAX_COLUMNS:
		raise ToolArgError("filters")
	for key, value in raw.items():
		if not (isinstance(value, str | int | float | bool) and len(str(value)) <= 200):
			raise ToolArgError("filters")
		if not isinstance(key, str) or len(key) > 60:
			raise ToolArgError("filters")
	return raw


def _cell(value: object, col: dict, row: dict, blocked: frozenset[str]) -> object:
	if value is None:
		return ""
	if col.get("fieldtype") not in NUMBER_TYPES:
		return value
	df = frappe._dict(fieldtype=col["fieldtype"], options=col.get("options"), precision=col.get("precision"))
	if df.fieldtype in ("Currency", "Float") and df.options:
		if currency_source(df.options) in blocked:
			return amount_text(value, df, None)
		if currency := own_currency(df.options, row):
			return amount_text(value, df, currency)
	# without the row: Frappe remembers a currency per document name, and report rows have none
	return format_value(value, df)


def _blocked(user: str) -> frozenset[str]:
	"""A report column does not say which DocType it was joined from, so fields are matched by name."""
	return frozenset(fn for (_dt, fn) in field_access.blocks(user))


def _column_blocked(fieldname: str, blocked: frozenset[str]) -> bool:
	# a Custom Report names a joined column `fieldname-doctype` if the report already has the name
	return fieldname in blocked or fieldname.split("-", 1)[0] in blocked


def _present(result: dict, doc, limit: int, user: str) -> HandlerReturn:
	blocked = _blocked(user)
	columns = [
		c
		for c in result.get("columns") or []
		if c.get("fieldname")
		and not c.get("hidden")
		and not _column_blocked(c["fieldname"], blocked)
		and c.get("fieldtype") not in SKIP_COLUMN_TYPES
	][:REPORT_MAX_COLUMNS]
	rows = [r for r in result.get("result") or [] if isinstance(r, dict)]
	total_row = None
	if result.get("add_total_row") and not result.get("skip_total_row") and len(rows) > 1:
		total_row = rows.pop()
	headers = [c.get("label") or c["fieldname"] for c in columns]
	body = [[_cell(r.get(c["fieldname"]), c, r, blocked) for c in columns] for r in rows[:limit]]
	text, shown = texttable.render(headers, body, REPORT_CELL_MAX_CHARS, MAIN_BUDGET)
	data: dict[str, Any] = {
		"report": doc.get("custom_report") or doc.name,
		"doctype": doc.ref_doctype,
		"table": text,
		"rows_shown": shown,
		"rows_total": len(rows),
		"has_more": len(rows) > shown,
	}
	money = [i for i, c in enumerate(columns) if c.get("fieldtype") == "Currency"]
	if money:
		raw_rows = [[rows[n].get(columns[i]["fieldname"]) for i in money] for n in range(shown)]
		data["raw"], _ = texttable.render([headers[i] for i in money], raw_rows, 30, RAW_BUDGET)
	if total_row is not None:
		cells = [_cell(total_row.get(c["fieldname"]), c, total_row, blocked) for c in columns]
		data["total_row"], _ = texttable.render(headers, [cells], REPORT_CELL_MAX_CHARS, MAIN_BUDGET)
	return {"ok": True, "data": data}


def _builder_filters(settings: dict, doctype: str, readable: frozenset[str]) -> list[list]:
	out = []
	for item in settings.get("filters") or []:
		ok = isinstance(item, list) and len(item) >= 4 and item[0] == doctype and item[1] in readable
		if not ok or str(item[2]).lower() not in FILTER_OPS:
			raise ToolArgError("report")  # a silently dropped filter would change the report
		out.append([item[1], str(item[2]).lower(), item[3]])
	return out


def _run_builder(doc, extra: dict, limit: int, user: str) -> HandlerReturn:
	doctype = doc.ref_doctype
	frappe.has_permission(doctype, "read", user=user, throw=True)
	fmetas = field_access.readable_fields(doctype, user)
	readable = names_of(fmetas)
	settings = json.loads(doc.json or "{}")
	if not isinstance(settings, dict):
		raise ToolArgError("report")
	filters = _builder_filters(settings, doctype, readable)
	try:
		filters += build_filters(extra, readable)
		wanted = [f[0] for f in settings.get("fields") or [] if isinstance(f, list) and f[1:] == [doctype]]
		fields = pick_fields(
			[w for w in wanted if w in readable][:REPORT_MAX_COLUMNS] or None,
			frappe.get_meta(doctype),
			fmetas,
		)
	except FieldNotAvailable as exc:
		return field_error(exc)
	rows = frappe.get_list(
		doctype, fields=fields, filters=filters, limit=limit + 1, order_by="modified desc", user=user
	)
	cleaned = clean_rows(rows[:limit], fmetas, user, doctype, frozenset(fields))
	labels = {f.fieldname: f.label for f in fmetas}
	headers = [labels.get(n, n) for n in fields]
	text, shown = texttable.render(
		headers, [[r.get(n, "") for n in fields] for r in cleaned], REPORT_CELL_MAX_CHARS, MAIN_BUDGET
	)
	data = {
		"report": doc.name,
		"doctype": doctype,
		"table": text,
		"rows_shown": shown,
		"has_more": len(rows) > limit or shown < len(cleaned),
	}
	return {"ok": True, "data": data}


def run_report(ctx: ToolContext, args: dict) -> HandlerReturn:
	name = args["report"]
	doc = get_report_doc(name)  # PermissionError or DoesNotExistError: same answer for the model
	if not runnable(doc) or not doc.ref_doctype:
		raise frappe.PermissionError
	require_app_records(doc.ref_doctype)
	if _restricted(doc, ctx.user):
		raise frappe.PermissionError
	filters = _scalar_filters(args.get("filters") or {})
	limit = args.get("limit", REPORT_MAX_ROWS)
	if doc.report_type == BUILDER:
		return _run_builder(doc, filters, limit, ctx.user)
	try:
		result = run(name, filters=filters, user=ctx.user, ignore_prepared_report=False)
	except frappe.ValidationError:
		return {"ok": False, "error_code": "report_failed"}
	return _present(result, doc, limit, ctx.user)
