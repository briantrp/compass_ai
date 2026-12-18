from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

MAX_PAGE_LENGTH = 50
MAX_MESSAGE_PAGE = 100
MAX_MESSAGE_CHARS = 8000


def require_session() -> None:
	"""Cookie session only: Guest and token (Authorization header) callers are refused."""
	request = getattr(frappe.local, "request", None)
	has_token = bool(request is not None and request.headers.get("Authorization"))
	if frappe.session.user == "Guest" or has_token:
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def require_role(role: str) -> None:
	frappe.only_for(role)


def clamp_page(start: int, page_length: int, default: int, maximum: int) -> tuple[int, int]:
	"""Return (offset, limit) with both bounded."""
	offset = max(int(start or 0), 0)
	limit = int(page_length or 0)
	if limit <= 0:
		limit = default
	return offset, min(limit, maximum)


def _get_owned(doctype: str, name: str, for_update: bool = False) -> Document:
	owner = frappe.db.get_value(doctype, name, "owner", for_update=for_update)
	# Same error for missing and foreign: no existence oracle.
	if owner is None or owner != frappe.session.user:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return frappe.get_doc(doctype, name)


def get_owned_conversation(name: str, *, for_update: bool = False) -> Document:
	return _get_owned("Compass Conversation", name, for_update)


def get_owned_message(name: str) -> Document:
	return _get_owned("Compass Message", name)


def can_read_document(
	doctype: str,
	name: str | None,
	user: str,
	memo: dict[tuple[str, str], bool] | None = None,
) -> bool:
	if not name:
		return False
	key = (doctype, name)
	if memo is not None and key in memo:
		return memo[key]
	try:
		allowed = bool(frappe.has_permission(doctype, "read", doc=name, user=user))
	except frappe.DoesNotExistError:
		allowed = False
	if memo is not None:
		memo[key] = allowed
	return allowed


def coded(code: str, message: str) -> str:
	return f"{code}: {message}"
