"""Which documents and fields a proposal may touch for a user. Everything here only narrows what Frappe
allows. Used when a proposal is made and again when it is approved."""

from __future__ import annotations

from typing import Final

import frappe
from frappe.model.workflow import get_workflow_name

from compass_ai import field_access, restrictions
from compass_ai.actions.values import EDITABLE_TYPES
from compass_ai.app_access import app_records_allowed, require_app_records

BLOCKED_PREFIXES: Final = ("Compass ", "Flow ")
# configuration of the site: users, roles, scripts, mail, workflows. Never changed through a proposal.
BLOCKED_MODULES: Final = frozenset({"Core", "Custom", "Email", "Integrations", "Automation", "Workflow"})


class Refused(Exception):
	"""A proposal that cannot be made or executed. `code` is one of `registry.ERROR_TEXTS`."""

	def __init__(self, code: str, field: str = "") -> None:
		super().__init__(code)
		self.code, self.field = code, field[:140]


def open_target(doctype: str, user: str):
	"""Meta of a DocType that proposals are allowed for. Missing and forbidden look the same."""
	if doctype.startswith(BLOCKED_PREFIXES):
		raise Refused("not_found_or_denied")
	meta = frappe.get_meta(doctype)
	require_app_records(doctype)
	# a DocType made on the site holds business data, whatever module its author picked
	if (
		(meta.module in BLOCKED_MODULES and not meta.custom)
		or meta.istable
		or meta.issingle
		or meta.is_virtual
	):
		raise Refused("not_found_or_denied")
	if restrictions.write_denied(user, doctype):
		raise Refused("not_found_or_denied")
	return meta


def load(doctype: str, name: str, ptype: str, *, for_update: bool = False):
	doc = frappe.get_doc(doctype, name, for_update=for_update)
	doc.check_permission(ptype)
	return doc


def readable_names(doctype: str, user: str) -> frozenset[str]:
	denied = restrictions.denied_fields(user, doctype)
	return frozenset(f.fieldname for f in field_access.readable_fields(doctype, user)) - denied


def _editable(df, readable, levels: set[int], *, new: bool) -> bool:
	return (
		df.fieldname in readable
		and df.fieldtype in EDITABLE_TYPES
		and (df.permlevel or 0) in levels
		and not df.read_only
		and not (df.get("fetch_from") and not df.get("fetch_if_empty"))
		and not (df.set_only_once and not new)
		# the record of a dynamic link is only chosen together with its type, in a new draft
		and not (df.fieldtype == "Dynamic Link" and not new)
	)


def writable_fields(meta, user: str, *, new: bool) -> dict:
	"""fieldname to DocField. Readable for Kai, writable at the user's permlevel, not set by the system."""
	readable = readable_names(meta.name, user)
	levels = {0, *meta.get_permlevel_access("write", user=user)}
	workflow = get_workflow_name(meta.name)
	state_field = (
		frappe.db.get_value("Workflow", workflow, "workflow_state_field") if workflow else "workflow_state"
	)
	return {
		df.fieldname: df
		for df in meta.fields
		if _editable(df, readable, levels, new=new)
		and df.fieldname != state_field  # a workflow step is a decision of its own
	}


def writable_tables(meta, user: str) -> dict:
	"""Table fields a new draft may fill."""
	readable = readable_names(meta.name, user)
	levels = {0, *meta.get_permlevel_access("write", user=user)}
	return {
		df.fieldname: df
		for df in meta.get_table_fields()
		if df.fieldname in readable and (df.permlevel or 0) in levels and not df.read_only
	}


def readable_columns(parent: str, table, user: str) -> frozenset[str]:
	denied = restrictions.denied_fields(user, table.options)
	fields = field_access.readable_fields(table.options, user, parenttype=parent)
	return frozenset(f.fieldname for f in fields) - denied


def writable_columns(meta, table, user: str) -> dict:
	"""Like `writable_fields`, for the rows of one table. Child permlevels follow the parent's roles."""
	if restrictions.write_denied(user, table.options):
		return {}
	child = frappe.get_meta(table.options)
	readable = readable_columns(meta.name, table, user)
	levels = {0, *child.get_permlevel_access("write", meta.name, user=user)}
	return {df.fieldname: df for df in child.fields if _editable(df, readable, levels, new=True)}


def link_ok(target: str, value: str, user: str) -> bool:
	try:
		return app_records_allowed(target) and bool(
			frappe.has_permission(target, "read", doc=value, user=user)
		)
	except frappe.DoesNotExistError:
		return False


def type_ok(doctype: str, user: str) -> bool:
	"""A DocType a proposal may point to: open to Kai and readable by the user."""
	if doctype.startswith(BLOCKED_PREFIXES):
		return False
	try:
		return app_records_allowed(doctype) and bool(frappe.has_permission(doctype, "read", user=user))
	except frappe.DoesNotExistError:
		return False


def types_a_reference(doc, fieldname: str) -> bool:
	"""Whether the field names the DocType of a filled Dynamic Link. That name cannot be changed with
	it, so changing the type alone would point the document somewhere else."""
	return any(
		df.fieldtype == "Dynamic Link" and df.options == fieldname and doc.get(df.fieldname)
		for df in doc.meta.fields
	)


def reference_ok(df, value: str, siblings: dict, user: str) -> bool:
	"""Link values must be open to the user. `siblings` are the other values of the same document or row."""
	if df.fieldtype == "Link":
		return type_ok(value, user) if df.options == "DocType" else link_ok(df.options, value, user)
	if df.fieldtype != "Dynamic Link":
		return True
	doctype = siblings.get(df.options)
	return isinstance(doctype, str) and type_ok(doctype, user) and link_ok(doctype, value, user)
