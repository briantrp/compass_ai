from __future__ import annotations

import frappe
from frappe import _

PRIVATE_PREFIX = "Compass "


def has_session_permission(doc, ptype: str | None = None, user: str | None = None) -> bool:
	"""Hook has_permission: only the owner or Administrator (hooks can only deny)."""
	if doc is None:
		return True
	return (user or frappe.session.user) in (doc.owner, "Administrator")


def session_query_conditions(user: str | None = None, doctype: str | None = None):
	"""Hook permission_query_conditions: list queries see own rows only."""
	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	return frappe.qb.DocType(doctype).owner == user


def block_share(doc, method: str | None = None) -> None:
	"""doc_events DocShare.validate: a DocShare overrides hook and condition, so forbid it."""
	if (doc.share_doctype or "").startswith(PRIVATE_PREFIX):
		frappe.throw(_("Compass records cannot be shared."), frappe.PermissionError)
