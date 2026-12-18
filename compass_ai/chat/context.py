"""Document context of a conversation. Rights are checked on every turn (PERM-03)."""

from __future__ import annotations

from dataclasses import dataclass

import frappe
from frappe.model.document import Document

from compass_ai import field_access
from compass_ai.app_access import app_records_allowed
from compass_ai.exceptions import ContextLost

CONTEXT_MAX_CHARS = 12_000


@dataclass(frozen=True, slots=True)
class ContextBlock:
	doctype: str
	name: str
	text: str


def can_read_context(
	doctype: str | None,
	name: str | None,
	user: str,
	memo: dict[tuple[str, str], bool] | None = None,
) -> bool:
	if not doctype:
		return True
	key = (doctype, name or "")
	if memo is not None and key in memo:
		return memo[key]
	try:
		allowed = app_records_allowed(doctype) and bool(
			frappe.has_permission(doctype, "read", doc=name, user=user)
		)
	except frappe.DoesNotExistError:
		allowed = False
	if memo is not None:
		memo[key] = allowed
	return allowed


def build_context(conversation: Document, user: str) -> tuple[ContextBlock, ...]:
	doctype, name = conversation.get("context_doctype"), conversation.get("context_name")
	if not doctype:
		return ()
	if not can_read_context(doctype, name, user):
		raise ContextLost
	try:
		snap = field_access.snapshot(doctype, name, user)
	except (frappe.PermissionError, frappe.DoesNotExistError) as exc:
		raise ContextLost from exc
	return (ContextBlock(doctype, name, field_access.as_text(snap)[:CONTEXT_MAX_CHARS]),)
