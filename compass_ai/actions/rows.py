"""Child table rows of a new draft. Every column of every row passes the same rules as a field of the
document itself, with the permlevels of the parent."""

from __future__ import annotations

from typing import Final

import frappe

from compass_ai.actions import targets
from compass_ai.actions.targets import Refused
from compass_ai.actions.values import MAX_FIELDS, BadValue, normalize, stored

MAX_ROWS: Final = 20


def _cell(df, value: object, row: dict, user: str, path: str) -> object:
	try:
		out = normalize(value, df.fieldtype, df.options)
	except BadValue as exc:
		raise Refused("invalid_arguments", path) from exc
	if out and not targets.reference_ok(df, out, row, user):
		raise Refused("invalid_arguments", path)
	return out


def normalize_rows(meta, table, raw: object, user: str) -> list[dict]:
	"""Checked rows of one table field. Unknown and forbidden columns look the same."""
	name = table.fieldname
	if not isinstance(raw, list) or not raw or len(raw) > MAX_ROWS:
		raise Refused("invalid_arguments", name)
	columns = targets.writable_columns(meta, table, user)
	rows = []
	for row in raw:
		if not isinstance(row, dict) or not row or len(row) > MAX_FIELDS:
			raise Refused("invalid_arguments", name)
		out = {}
		for fieldname, value in row.items():
			df = columns.get(fieldname)
			if df is None:
				raise Refused("field_not_available", f"{name}.{fieldname}")
			out[fieldname] = _cell(df, value, row, user, f"{name}.{fieldname}")
		rows.append(out)
	return rows


def preview(table, rows: list[dict]) -> dict:
	"""The change entry of a table: columns in the order of the form, only those the proposal fills."""
	used = {fieldname for row in rows for fieldname in row}
	columns = [
		{"fieldname": df.fieldname, "label": df.label or df.fieldname, "fieldtype": df.fieldtype}
		for df in frappe.get_meta(table.options).fields
		if df.fieldname in used
	]
	return {
		"fieldname": table.fieldname,
		"label": table.label or table.fieldname,
		"old": "",
		"new": rows,
		"fieldtype": "Table",
		"columns": columns,
	}


def apply(doc, table, rows: list[dict]) -> None:
	child = frappe.get_meta(table.options)
	doc.set(table.fieldname, [])
	for row in rows:
		values = {name: stored(value, child.get_field(name).fieldtype) for name, value in row.items()}
		doc.append(table.fieldname, values)


def visible(change: dict, doctype: str, user: str) -> dict:
	"""A stored table change cut down to the columns the user may still read."""
	table = frappe.get_meta(doctype).get_field(change["fieldname"])
	readable = targets.readable_columns(doctype, table, user)
	return {
		**change,
		"columns": [c for c in change.get("columns", []) if c["fieldname"] in readable],
		"new": [{k: v for k, v in row.items() if k in readable} for row in change["new"]],
	}
