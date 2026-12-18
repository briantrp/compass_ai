"""Helpers of the indexer that need no embedding: field labels and the orphan sweep."""

from __future__ import annotations

import frappe

from compass_ai.constants import RECONCILE_MAX_ORPHANS
from compass_ai.rag import store

RECONCILE_CURSOR_KEY = "compass:reconcile_cursor"


def label(doctype: str, path: str) -> str:
	if path.startswith("_comment:"):
		return "Comment"
	if path.startswith("_file:"):
		return "Attachment"
	parts = path.split(".")
	target = doctype
	if len(parts) == 3:  # <table>.<row>.<field>
		table = frappe.get_meta(doctype).get_field(parts[0])
		target = table.options if table else doctype
	field = frappe.get_meta(target).get_field(parts[-1])
	return (field.label if field and field.label else parts[-1]) or path


def reconcile_orphans() -> None:
	cursor = frappe.cache.get_value(RECONCILE_CURSOR_KEY)
	pairs = store.list_docs(tuple(cursor) if cursor else None, RECONCILE_MAX_ORPHANS)
	by_type: dict[str, list[str]] = {}
	for doctype, name in pairs:
		by_type.setdefault(doctype, []).append(name)
	for doctype, names in by_type.items():
		present: set[str] = set()
		if frappe.db.table_exists(doctype):
			t = frappe.qb.DocType(doctype)
			present = {r[0] for r in frappe.qb.from_(t).select(t.name).where(t.name.isin(names)).run()}
		for name in set(names) - present:
			store.delete_doc(doctype, name)
	frappe.db.commit()  # job: one orphan page per transaction
	if len(pairs) < RECONCILE_MAX_ORPHANS:
		frappe.cache.delete_value(RECONCILE_CURSOR_KEY)
	else:
		frappe.cache.set_value(RECONCILE_CURSOR_KEY, list(pairs[-1]))
