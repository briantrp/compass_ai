"""Keyword search for `search_records`: names only, and no probing of closed fields."""

from __future__ import annotations

from typing import Final

import frappe
from frappe.utils.global_search import search as global_search

from compass_ai import field_access

KEYWORD_CANDIDATES: Final = 100


def _index_holds_closed_field(doctype: str, user: str, readable: frozenset[str]) -> bool:
	"""The global search index holds values: a hit would confirm what a field contains that the user may
	not read (permission level, block list, restriction per role, hidden or masked)."""

	def closed(meta, names: frozenset[str]) -> bool:
		return any(df.fieldname not in names for df in meta.get_global_search_fields())

	meta = frappe.get_meta(doctype)
	if closed(meta, readable | {"name"}):
		return True
	open_tables = {f.fieldname for f in field_access.readable_fields(doctype, user) if f.fieldtype == "Table"}
	for table in meta.get_table_fields():
		child = frappe.get_meta(table.options)
		if not child.get_global_search_fields():
			continue
		if table.fieldname not in open_tables:
			return True
		rows = field_access.readable_fields(table.options, user, parenttype=doctype)
		if closed(child, frozenset(f.fieldname for f in rows) | {"name"}):
			return True
	return False


def _search_readable(doctype: str, text: str, user: str, readable: frozenset[str]) -> list[str]:
	"""Same question asked only of the fields the user may see (parent fields; child rows are left out)."""
	fields = [df.fieldname for df in frappe.get_meta(doctype).get_global_search_fields()]
	wanted = dict.fromkeys(["name", *(f for f in fields if f in readable)])
	return frappe.get_list(
		doctype,
		or_filters=[[f, "like", f"%{text}%"] for f in wanted],
		pluck="name",
		limit=KEYWORD_CANDIDATES,
		user=user,
	)


def keyword_names(doctype: str, text: str, user: str, readable: frozenset[str]) -> list[str]:
	"""Names only. The global search content never leaves this function."""
	if _index_holds_closed_field(doctype, user, readable):
		return [str(name) for name in _search_readable(doctype, text, user, readable)]
	rows = global_search(text=text.replace("&", " "), start=0, limit=KEYWORD_CANDIDATES, doctype=doctype)
	return [str(r["name"]) for r in rows if r.get("name")]
