"""Page context: the document the user looks at in the desk while asking (one per turn).

The client only names a (doctype, name) pair. Nothing it sends is believed: the pair is checked
for the user on the day it is sent and again when the answer is built, and the field values come
from `field_access.snapshot`, the same gate as every tool and the summary.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Final, Literal

import frappe

from compass_ai import field_access
from compass_ai.app_access import app_records_allowed
from compass_ai.chat.context import CONTEXT_MAX_CHARS, ContextBlock

Status = Literal["ok", "not_permitted", "not_found", "none"]
NAME_MAX_CHARS: Final = 140  # Frappe name length
BLOCKED_PREFIXES: Final = ("Compass ", "Flow ")  # same rule as the record tools
SAFE_NAME: Final = re.compile(r"^[\w][\w .:/#@()+-]{0,139}$")


class InvalidPageContext(ValueError):
	"""The request field has the wrong shape. A permission problem is a status, not this."""


@dataclass(frozen=True, slots=True)
class PageRef:
	doctype: str
	name: str


@dataclass(frozen=True, slots=True)
class PageContext:
	status: Status
	ref: PageRef | None = None
	block: ContextBlock | None = None


def parse(raw: object) -> PageRef | None:
	"""None means no page context (null, empty object). Anything malformed raises."""
	if isinstance(raw, str):
		if not raw.strip():
			return None
		try:
			raw = json.loads(raw)
		except ValueError as exc:
			raise InvalidPageContext from exc
	if raw is None:
		return None
	if not isinstance(raw, dict):
		raise InvalidPageContext
	doctype, name = raw.get("doctype"), raw.get("name")
	if doctype in (None, "") and name in (None, ""):
		return None
	if not isinstance(doctype, str) or not isinstance(name, str):
		raise InvalidPageContext
	doctype, name = doctype.strip(), name.strip()
	if not doctype or not name or len(doctype) > NAME_MAX_CHARS or len(name) > NAME_MAX_CHARS:
		raise InvalidPageContext
	return PageRef(doctype, name)


def _type_status(doctype: str, user: str) -> Status:
	"""Status for the DocType alone, before a document name is looked at (no existence oracle)."""
	if not frappe.db.exists("DocType", doctype):
		return "not_found"
	if doctype.startswith(BLOCKED_PREFIXES):
		return "not_permitted"
	meta = frappe.get_meta(doctype)
	if meta.istable or meta.is_virtual:
		return "not_found"
	if meta.issingle or not app_records_allowed(doctype):
		return "not_permitted"
	if not frappe.has_permission(doctype, "read", user=user):
		return "not_permitted"
	return "ok"


def check(ref: PageRef | None, user: str) -> Status:
	"""Cheap check used when the message is sent."""
	if ref is None:
		return "none"
	status = _type_status(ref.doctype, user)
	if status != "ok":
		return status
	if not frappe.db.exists(ref.doctype, ref.name):
		return "not_found"
	try:
		allowed = frappe.has_permission(ref.doctype, "read", doc=ref.name, user=user)
	except frappe.DoesNotExistError:
		return "not_found"
	return "ok" if allowed else "not_permitted"


def build(ref: PageRef | None, user: str) -> PageContext:
	"""Fresh read for one turn, as `user`. A block exists only for status ok."""
	status = check(ref, user)
	if ref is None or status != "ok":
		return PageContext(status)
	try:
		snap = field_access.snapshot(ref.doctype, ref.name, user)
	except frappe.PermissionError:
		return PageContext("not_permitted")
	except frappe.DoesNotExistError:
		return PageContext("not_found")
	text = field_access.as_text(snap)[:CONTEXT_MAX_CHARS]
	return PageContext("ok", ref, ContextBlock(ref.doctype, ref.name, text))


def describe(ref: PageRef) -> str:
	"""Trusted sentence for the system prompt. A name that looks odd stays out: it is user data."""
	label = f"{ref.doctype} {ref.name}" if SAFE_NAME.match(ref.name) else ref.doctype
	return (
		f"The user is looking at this document right now: {label}. 'This document', 'here' and "
		"similar words in the question refer to it. Its field values are in the untrusted block "
		f"source context:{ref.doctype.lower()} before the question. Read it first, use tools only "
		"for what it does not hold."
	)
