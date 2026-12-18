"""Read tools over documents: search_records, get_record, count_records (design 5.10).
Every handler runs as ctx.user. Fields come from field_access only; filters and sort are checked
against the same list, so a hidden field can neither be read nor probed."""

from __future__ import annotations

import re
from typing import Any, Final

import frappe
from frappe.query_builder.functions import Count
from frappe.utils.global_search import search as global_search

from compass_ai import field_access
from compass_ai.app_access import app_records_allowed, require_app_records
from compass_ai.constants import FIELD_VALUE_MAX_CHARS, TOOL_RESULT_MAX_ROWS
from compass_ai.field_rules import LINK_MASK, FieldMeta, clean_value
from compass_ai.tools.schema import ToolArgError
from compass_ai.types import HandlerReturn, ToolContext
from compass_ai.value_format import (
	FORMATTED_TYPES,
	currency_dependency,
	currency_fallback_fields,
	currency_raw,
	format_for_model,
	format_standard_datetime,
)

DEFAULT_LIMIT: Final = 10
MAX_FILTERS: Final = 8
MAX_FILTER_VALUES: Final = 20
MAX_FILTER_STR: Final = 200
KEYWORD_CANDIDATES: Final = 100
MAX_DEFAULT_FIELDS: Final = 8
STANDARD_FIELDS: Final = ("name", "creation", "modified")
BLOCKED_PREFIXES: Final = ("Compass ", "Flow ")
FILTER_OPS: Final = frozenset({"=", "!=", "<", ">", "<=", ">=", "like", "in", "not in", "is", "between"})
LIST_OPS: Final = frozenset({"in", "not in", "between"})
FIELD_RE: Final = re.compile(r"^[a-z_][a-z0-9_]{0,139}$")
Scalar = str | int | float | bool | None


class FieldNotAvailable(Exception):
	"""Unknown and forbidden fields look the same on purpose (no probing of field names)."""

	def __init__(self, name: str) -> None:
		super().__init__("field_not_available")
		self.name = name


def field_error(exc: FieldNotAvailable) -> HandlerReturn:
	# fixed English text for the model; the name is the model's own argument, not document data
	return {
		"ok": False,
		"error_code": "field_not_available",
		"data": f"Field {exc.name[:140]} is not available.",
	}


def names_of(fields: tuple[FieldMeta, ...]) -> frozenset[str]:
	# Table fields are never selectable or filterable; only get_record returns child rows
	return frozenset(f.fieldname for f in fields if f.fieldtype != "Table")


def open_doctype(doctype: str, user: str):
	"""Meta and readable fields, or an error that the registry maps to not_found_or_denied."""
	if doctype.startswith(BLOCKED_PREFIXES):
		raise frappe.PermissionError
	meta = frappe.get_meta(doctype)  # unknown: DoesNotExistError
	# before the kind check, so a closed app does not reveal what kind of DocType it holds
	require_app_records(doctype)
	if meta.istable or meta.issingle or meta.is_virtual:
		raise ToolArgError("doctype")
	frappe.has_permission(doctype, "read", user=user, throw=True)
	return meta, field_access.readable_fields(doctype, user)


def _scalar(value: object, field: str) -> Scalar:
	if isinstance(value, str):
		if len(value) > MAX_FILTER_STR:
			raise ToolArgError("filters")
		return value
	if value is None or isinstance(value, bool | int | float):
		return value
	raise ToolArgError("filters")


def _filter(field: str, raw: object) -> list:
	if not isinstance(raw, list):
		return [field, "=", _scalar(raw, field)]
	if len(raw) != 2 or not isinstance(raw[0], str):
		raise ToolArgError("filters")
	op = raw[0].strip().lower()
	if op not in FILTER_OPS:
		raise ToolArgError("filters")
	value = raw[1]
	if op in LIST_OPS:
		if not isinstance(value, list) or not value or len(value) > MAX_FILTER_VALUES:
			raise ToolArgError("filters")
		if op == "between" and len(value) != 2:
			raise ToolArgError("filters")
		return [field, op, [_scalar(v, field) for v in value]]
	return [field, op, _scalar(value, field)]


def _known(name: object, readable: frozenset[str]) -> str:
	if not isinstance(name, str) or not FIELD_RE.match(name):
		raise FieldNotAvailable(str(name))
	if name not in readable and name not in STANDARD_FIELDS:
		raise FieldNotAvailable(name)
	return name


def build_filters(raw: dict, readable: frozenset[str]) -> list[list]:
	if not isinstance(raw, dict) or len(raw) > MAX_FILTERS:
		raise ToolArgError("filters")
	return [_filter(_known(name, readable), value) for name, value in raw.items()]


def keyword_names(doctype: str, text: str) -> list[str]:
	"""Names only. The global search content never leaves this function."""
	rows = global_search(text=text.replace("&", " "), start=0, limit=KEYWORD_CANDIDATES, doctype=doctype)
	return [str(r["name"]) for r in rows if r.get("name")]


def pick_fields(requested: list[str] | None, meta, fmetas: tuple[FieldMeta, ...]) -> list[str]:
	readable = names_of(fmetas)
	if requested:
		picked = [_known(n, readable) for n in requested]
		return ["name", *[n for n in dict.fromkeys(picked) if n != "name"]]
	chosen = ["name"]
	if meta.title_field and meta.title_field in readable:
		chosen.append(meta.title_field)
	by_name = {f.fieldname: f for f in fmetas}
	for df in meta.fields:
		if df.in_list_view and df.fieldname in readable and df.fieldname not in chosen:
			chosen.append(df.fieldname)
		if len(chosen) >= MAX_DEFAULT_FIELDS:
			break
	return [n for n in chosen if n == "name" or n in by_name]


def order_clause(sort_by: str | None, sort_order: str | None, readable: frozenset[str]) -> str:
	if not sort_by:
		return "modified desc"
	direction = sort_order if sort_order in ("asc", "desc") else "desc"
	return f"{_known(sort_by, readable)} {direction}"


def _link_ok(target: str, value: str, user: str, memo: dict[tuple[str, str], bool]) -> bool:
	key = (target, value)
	if key not in memo:
		try:
			memo[key] = app_records_allowed(target) and bool(
				frappe.has_permission(target, "read", doc=value, user=user)
			)
		except frappe.DoesNotExistError:
			memo[key] = False
	return memo[key]


def _clean_cell(f: FieldMeta, row: dict, user: str, memo: dict, readable: frozenset[str]) -> str:
	raw = row.get(f.fieldname)
	if f.fieldtype in FORMATTED_TYPES:
		return format_for_model(raw, f, row, readable)
	if f.fieldtype in ("Link", "Dynamic Link"):
		if raw in (None, ""):
			return ""
		target = f.options if f.fieldtype == "Link" else row.get(f.options)
		return str(raw) if target and _link_ok(target, str(raw), user, memo) else LINK_MASK
	return clean_value(raw, f.fieldtype, FIELD_VALUE_MAX_CHARS)


def clean_rows(
	rows: list[dict],
	fmetas: tuple[FieldMeta, ...],
	user: str,
	doctype: str = "",
	shown: frozenset[str] | None = None,
) -> list[dict]:
	"""Keep only readable keys, clean values, mask links the user may not open (one check per target).

	`shown` limits the output to the requested fields: the query may hold more (the currency field of
	an amount), which is used for formatting only. Money, floats, dates and times come out as the site
	shows them; `_raw` holds the plain number of each Currency field for sums."""
	by_name = {f.fieldname: f for f in fmetas if f.fieldtype != "Table"}
	readable = names_of(fmetas)
	memo: dict[tuple[str, str], bool] = {}
	out = []
	for row in rows:
		clean: dict[str, Any] = {}
		raw_amounts: dict[str, float] = {}
		context = frappe._dict(row, doctype=doctype)
		for key, value in row.items():
			if shown is not None and key not in shown:
				continue
			if key in STANDARD_FIELDS:
				clean[key] = format_standard_datetime(value) if key != "name" else str(value)
			elif key in by_name and (cell := _clean_cell(by_name[key], context, user, memo, readable)):
				clean[key] = cell
				if (amount := currency_raw(value, by_name[key])) is not None:
					raw_amounts[key] = amount
		if raw_amounts:
			clean["_raw"] = raw_amounts
		out.append(clean)
	return out


def _query_fields(fields: list[str], fmetas: tuple[FieldMeta, ...]) -> list[str]:
	"""Requested fields plus the readable currency fields (own, document, company) amounts need."""
	by_name = {f.fieldname: f for f in fmetas}
	readable = names_of(fmetas)
	extra: dict[str, None] = {}
	for meta in (by_name[n] for n in fields if n in by_name):
		for dep in (currency_dependency(meta), *currency_fallback_fields(meta)):
			if dep and dep in readable and dep not in fields:
				extra[dep] = None
	return [*fields, *extra]


def link_targets(fmetas: tuple[FieldMeta, ...], keys: Any) -> dict[str, str]:
	"""Field name -> target DocType for plain Link fields, so the model can link names it shows."""
	wanted = set(keys)
	return {
		f.fieldname: f.options
		for f in fmetas
		if f.fieldtype == "Link" and f.options and f.fieldname in wanted and app_records_allowed(f.options)
	}


def search_records(ctx: ToolContext, args: dict) -> HandlerReturn:
	doctype = args["doctype"]
	meta, fmetas = open_doctype(doctype, ctx.user)
	readable = names_of(fmetas)
	limit = args.get("limit", DEFAULT_LIMIT)
	try:
		filters = build_filters(args.get("filters") or {}, readable)
		fields = pick_fields(args.get("fields"), meta, fmetas)
		order = order_clause(args.get("sort_by"), args.get("sort_order"), readable)
	except FieldNotAvailable as exc:
		return field_error(exc)
	if text := args.get("text"):
		filters.append(["name", "in", keyword_names(doctype, text) or [""]])  # [""] matches nothing
	# get_list drops unknown fields silently, so every name was checked above
	rows = frappe.get_list(
		doctype,
		fields=_query_fields(fields, fmetas),
		filters=filters,
		order_by=order,
		limit=limit + 1,
		user=ctx.user,
	)
	cleaned = clean_rows(rows[:limit], fmetas, ctx.user, doctype, frozenset(fields))
	data: dict[str, Any] = {"doctype": doctype, "rows": cleaned, "has_more": len(rows) > limit}
	if targets := link_targets(fmetas, {k for r in cleaned for k in r}):
		data["link_targets"] = targets
	return {"ok": True, "data": data}


def get_record(ctx: ToolContext, args: dict) -> HandlerReturn:
	doctype = args["doctype"]
	meta, fmetas = open_doctype(doctype, ctx.user)
	snap = field_access.snapshot(doctype, args["name"], ctx.user)
	fields = {f.fieldname: f.value for f in snap.fields}
	tables = {
		t.fieldname: {
			"rows": [{c.fieldname: c.value for c in row} for row in t.rows[:TOOL_RESULT_MAX_ROWS]],
			"truncated": t.truncated or len(t.rows) > TOOL_RESULT_MAX_ROWS,
		}
		for t in snap.tables
	}
	# title only from the snapshot: get_title() could read a field the user may not see
	label = (fields.get(meta.title_field) if meta.title_field else None) or snap.name
	data: dict[str, Any] = {"doctype": doctype, "name": snap.name, "fields": fields, "tables": tables}
	if amounts := {f.fieldname: f.raw for f in snap.fields if f.raw is not None}:
		data["_raw"] = amounts
	if targets := link_targets(fmetas, fields):
		data["link_targets"] = targets
	ref = ctx.sources.add(doctype, snap.name, label)
	if ref:
		data["source_n"] = ref.n
	return {
		"ok": True,
		"data": data,
		"sources": [{"doctype": doctype, "docname": snap.name, "label": label}],
	}


def count_records(ctx: ToolContext, args: dict) -> HandlerReturn:
	doctype = args["doctype"]
	_meta, fmetas = open_doctype(doctype, ctx.user)
	try:
		filters = build_filters(args.get("filters") or {}, names_of(fmetas))
	except FieldNotAvailable as exc:
		return field_error(exc)
	query = frappe.get_list(
		doctype, filters=filters, fields=["name"], user=ctx.user, order_by=None, run=False
	)
	count = frappe.qb.from_(query).select(Count("*")).run()[0][0]
	return {"ok": True, "data": {"doctype": doctype, "count": int(count)}}
