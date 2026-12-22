"""aggregate_records: sum, average, minimum, maximum and count computed by the database.

The query is first built by frappe.get_list for the user (role rules, User Permissions, sharing,
permission query hooks) and only then grouped around that sub query. The model never adds numbers."""

from __future__ import annotations

import dataclasses
from typing import Any, Final

import frappe
from frappe.utils import flt
from pypika import Field, Order
from pypika.functions import Avg, Count, Max, Min, Sum
from pypika.terms import CustomFunction

from compass_ai import field_access
from compass_ai.constants import AGGREGATE_MAX_GROUPS, FIELD_VALUE_MAX_CHARS
from compass_ai.field_rules import LINK_MASK, FieldMeta, clean_value
from compass_ai.tools import texttable
from compass_ai.tools.records import (
	FieldNotAvailable,
	_link_ok,
	build_filters,
	field_error,
	names_of,
	open_doctype,
)
from compass_ai.tools.schema import ToolArgError
from compass_ai.types import HandlerReturn, ToolContext
from compass_ai.value_format import FORMATTED_TYPES, currency_dependency, format_for_model

NUMERIC: Final = frozenset({"Currency", "Float", "Int", "Long Int", "Percent", "Duration"})
INTEGERS: Final = frozenset({"Int", "Long Int"})
DATES: Final = frozenset({"Date", "Datetime"})
GROUPABLE: Final = frozenset({"Link", "Select", "Data", "Check", "Int", "Dynamic Link", *DATES})
STANDARD_DATES: Final = ("creation", "modified")
FUNCTIONS: Final = {"sum": Sum, "avg": Avg, "min": Min, "max": Max}
PERIOD_FORMATS: Final = {"day": "%Y-%m-%d", "week": "%x-W%v", "month": "%Y-%m", "year": "%Y"}
DEFAULT_PERIOD: Final = "month"
EMPTY_GROUP: Final = "(empty)"
FORMAT = CustomFunction("DATE_FORMAT", ["value", "pattern"])

# a reminder where the decision is taken: a grouped result is an evaluation, not a list of records
CHART_HINT = "Evaluation: show these groups as a chart block, unless the user asked for a list."


@dataclasses.dataclass(frozen=True, slots=True)
class Plan:
	function: str
	value: FieldMeta | None
	group: FieldMeta | None
	period: str
	currency_ref: str | None


def _field(name: str | None, by_name: dict[str, FieldMeta]) -> FieldMeta | None:
	if name is None:
		return None
	if name in STANDARD_DATES:
		return FieldMeta(name, name, "Datetime", "", 0, False, False, False)
	if name not in by_name:
		raise FieldNotAvailable(name)
	return by_name[name]


def make_plan(args: dict, fmetas: tuple[FieldMeta, ...]) -> Plan:
	by_name = {f.fieldname: f for f in fmetas if f.fieldtype != "Table"}
	function = args.get("function", "count")
	value = _field(args.get("field"), by_name)
	if function != "count":
		allowed = NUMERIC | DATES if function in ("min", "max") else NUMERIC
		if value is None or value.fieldtype not in allowed:
			raise ToolArgError("field")
	group = _field(args.get("group_by"), by_name)
	if group is not None and group.fieldtype not in GROUPABLE:
		raise ToolArgError("group_by")
	period = args.get("period", "")
	is_date = group is not None and group.fieldtype in DATES
	if period and not is_date:
		raise ToolArgError("period")
	period = (period or DEFAULT_PERIOD) if is_date else ""
	currency_ref = None
	if function != "count" and value is not None and value.fieldtype == "Currency":
		dep = currency_dependency(value)
		# mixed currencies are never added up: one row per currency (or company) instead
		currency_ref = dep if dep in by_name else None
	return Plan(function, value, group, period, currency_ref)


def _inner_fields(plan: Plan) -> list[str]:
	names = [plan.group.fieldname if plan.group else None, plan.value.fieldname if plan.value else None]
	names.append(plan.currency_ref)
	picked = list(dict.fromkeys(n for n in names if n))
	return picked or ["name"]


def _outer_query(inner: Any, plan: Plan, limit: int) -> Any:
	cols, keys = [], []
	if plan.group:
		group = Field(plan.group.fieldname)
		expr = FORMAT(group, PERIOD_FORMATS[plan.period]) if plan.period else group
		cols.append(expr.as_("grp"))
		keys.append(expr)
	if plan.currency_ref:
		cols.append(Field(plan.currency_ref).as_("cur"))
		keys.append(Field(plan.currency_ref))
	if plan.function == "count" or plan.value is None:
		measure = Count("*")
	else:
		measure = FUNCTIONS[plan.function](Field(plan.value.fieldname))
	query = frappe.qb.from_(inner).select(*cols, measure.as_("val"))
	if keys:
		query = query.groupby(*keys)
	if plan.period:
		query = query.orderby(Field("grp"), order=Order.asc)
	else:
		query = query.orderby(Field("val"), order=Order.desc)
	return query.limit(limit + 1)


def _group_label(raw: object, plan: Plan, user: str, memo: dict) -> str:
	group = plan.group
	if group is None:
		return "all"
	if raw in (None, ""):
		return EMPTY_GROUP
	if plan.period:
		return str(raw)
	if group.fieldtype == "Check":
		return "yes" if raw else "no"
	if group.fieldtype == "Link":
		return str(raw) if _link_ok(group.options, str(raw), user, memo) else LINK_MASK
	if group.fieldtype == "Dynamic Link":
		return LINK_MASK  # the target DocType is not part of the grouped columns
	return clean_value(raw, group.fieldtype, FIELD_VALUE_MAX_CHARS) or EMPTY_GROUP


def _measure_text(raw: object, plan: Plan, doctype: str, cur: object, readable: frozenset[str]) -> str:
	if plan.function == "count" or plan.value is None:
		return str(int(raw or 0))
	if raw is None:
		return ""
	meta = plan.value
	if meta.fieldtype in ("Int", "Long Int"):
		if plan.function != "avg":
			return str(int(raw))
		meta = dataclasses.replace(meta, fieldtype="Float")
	if meta.fieldtype not in FORMATTED_TYPES:
		return str(raw)
	doc = frappe._dict({"doctype": doctype, **({plan.currency_ref: cur} if plan.currency_ref else {})})
	return format_for_model(raw, meta, doc, readable)


def _raw_number(raw: object, plan: Plan) -> int | float | str:
	"""Plain number for calculation; empty for dates and for no data."""
	if raw is None:
		return ""
	if plan.function == "count" or (plan.value is not None and plan.value.fieldtype in INTEGERS):
		return int(raw) if plan.function != "avg" else round(flt(raw), 6)
	return round(flt(raw), 6) if plan.value is not None and plan.value.fieldtype in NUMERIC else ""


def aggregate_records(ctx: ToolContext, args: dict) -> HandlerReturn:
	doctype = args["doctype"]
	_meta, fmetas = open_doctype(doctype, ctx.user)
	readable = names_of(fmetas)
	limit = args.get("limit", AGGREGATE_MAX_GROUPS)
	try:
		filters = build_filters(args.get("filters") or {}, readable)
		plan = make_plan(args, fmetas)
	except FieldNotAvailable as exc:
		return field_error(exc)
	# without its currency field an amount would be summed across currencies
	if plan.function != "count" and plan.value and plan.value.fieldtype == "Currency":
		if (doctype, currency_dependency(plan.value)) in field_access.blocks(ctx.user):
			raise ToolArgError("field")
	inner = frappe.get_list(
		doctype, fields=_inner_fields(plan), filters=filters, user=ctx.user, order_by=None, run=False
	)
	rows = _outer_query(inner, plan, limit).run(as_dict=True)
	memo: dict[tuple[str, str], bool] = {}
	table, headers = [], ["group", plan.function if plan.value else "count", "raw"]
	if plan.currency_ref:
		headers.append(plan.currency_ref)
	for row in rows[:limit]:
		raw = row.get("val")
		line = [
			_group_label(row.get("grp"), plan, ctx.user, memo),
			_measure_text(raw, plan, doctype, row.get("cur"), readable),
			_raw_number(raw, plan),
		]
		if plan.currency_ref:
			line.append(row.get("cur") or "")
		table.append(line)
	text, shown = texttable.render(headers, table, FIELD_VALUE_MAX_CHARS)
	data: dict[str, Any] = {
		"doctype": doctype,
		"function": plan.function,
		"field": plan.value.fieldname if plan.value else None,
		"group_by": plan.group.fieldname if plan.group else None,
		"period": plan.period or None,
		"rows": text,
		"groups_shown": shown,
		"has_more": len(rows) > limit or shown < len(table),
	}
	if plan.group and len(table) > 1:
		data["display"] = CHART_HINT
	return {"ok": True, "data": data}
