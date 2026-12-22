"""Restrictions per role (`Compass Restriction`): deny a tool, writing a DocType, or a field.

They only narrow what Frappe already allows. Deny wins: one denied role is enough, and there is no
exemption for System Manager. Every rule is read from the database on each call, so a new rule holds
for the next lookup of a running job and no cache can serve a stale "allowed".
"""

from __future__ import annotations

from dataclasses import dataclass

import frappe

from compass_ai.field_rules import parse_field_path

DOCTYPE = "Compass Restriction"
# roles every signed-in account has but that have no `Has Role` row
AUTOMATIC_ROLES = ("All", "Desk User")


@dataclass(frozen=True, slots=True)
class Rule:
	restriction_type: str
	tool: str | None
	document_type: str | None
	fieldname: str | None


def _roles(user: str) -> list[str]:
	if user == "Administrator":
		# get_roles gives Administrator every role that exists, which would apply every rule to them
		assigned = frappe.get_all("Has Role", filters={"parent": user, "parenttype": "User"}, pluck="role")
		return [*assigned, *AUTOMATIC_ROLES]
	return frappe.get_roles(user)


def _rules(user: str, restriction_type: str, **target: str) -> list[Rule]:
	# get_all: rules are configuration that applies to the user, not data the user reads
	rows = frappe.get_all(
		DOCTYPE,
		filters={"role": ("in", _roles(user)), "restriction_type": restriction_type, **target},
		fields=["restriction_type", "tool", "document_type", "fieldname"],
	)
	return [Rule(r.restriction_type, r.tool, r.document_type, r.fieldname) for r in rows]


def denied_tools(user: str) -> set[str]:
	"""Names of the tools that must not be offered to `user` and are refused if called."""
	return {r.tool for r in _rules(user, "Tool") if r.tool}


def write_denied(user: str, doctype: str) -> bool:
	"""True when no write tool may create or change documents of `doctype` for `user`."""
	return bool(_rules(user, "Write", document_type=doctype))


def denied_fields(user: str, doctype: str) -> set[str]:
	"""Fields of `doctype` (a child DocType for child rows) not read, written or sent for `user`."""
	return {r.fieldname for r in _rules(user, "Field", document_type=doctype) if r.fieldname}


def denied_pairs(user: str) -> frozenset[tuple[str, str]]:
	"""Every denied (doctype, fieldname) of `user`, in the shape of the admin block list."""
	return frozenset(
		(r.document_type, r.fieldname) for r in _rules(user, "Field") if r.document_type and r.fieldname
	)


def _table_doctypes(doctype: str) -> tuple[str, ...]:
	return tuple(df.options for df in frappe.get_meta(doctype).get_table_fields())


def document_has_denied_fields(user: str, doctype: str) -> bool:
	"""On the DocType itself or on one of its child tables."""
	denied = {dt for dt, _fieldname in denied_pairs(user)}
	return bool(denied) and not denied.isdisjoint((doctype, *_table_doctypes(doctype)))


def chunk_withheld(user: str, doctype: str, path: str) -> bool:
	"""An indexed field value the user must not see. Comment and file text is no field."""
	parsed = parse_field_path(path)
	if parsed.kind in ("comment", "file"):
		return False
	if parsed.kind == "field":
		return parsed.fieldname in denied_fields(user, doctype)
	if parsed.table in denied_fields(user, doctype):
		return True
	table = next(
		(t for t in frappe.get_meta(doctype).get_table_fields() if t.fieldname == parsed.table), None
	)
	return table is None or parsed.fieldname in denied_fields(user, table.options)
