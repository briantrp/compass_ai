from __future__ import annotations

import frappe


def execute() -> None:
	"""Existing rows keep today's behaviour: records_enabled follows rag_enabled. Apps without a row
	stay off. Idempotent: only rows that have RAG on and records off are touched."""
	if not frappe.db.has_column("Compass App Access", "records_enabled"):
		return
	frappe.db.sql(
		"UPDATE `tabCompass App Access` SET records_enabled = 1 WHERE rag_enabled = 1 AND records_enabled = 0"
	)
