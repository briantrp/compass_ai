"""One check and one execution per write tool. `check` validates arguments against today's rights and
returns what would change. It writes nothing; `execute` does the write as the current user."""

from __future__ import annotations

from dataclasses import dataclass, field

import frappe
from frappe.desk.form.utils import add_comment as frappe_add_comment

from compass_ai.actions import rehearsal, rows, targets
from compass_ai.actions.targets import Refused
from compass_ai.actions.values import (
	COMMENT_MAX_CHARS,
	MAX_FIELDS,
	BadValue,
	as_html,
	has_placeholder,
	normalize,
	stored,
)
from compass_ai.field_rules import LINK_MASK


@dataclass(frozen=True, slots=True)
class Plan:
	doctype: str
	name: str  # empty for a new document
	payload: dict  # normalized tool arguments
	changes: list[dict] = field(default_factory=list)  # {fieldname, label, old, new, fieldtype}
	text: str = ""
	modified: str = ""


def _document(doctype: str, user: str, name: str, ptype: str):
	targets.open_target(doctype, user)
	return targets.load(doctype, name, ptype)


def _comment(args: dict, user: str) -> Plan:
	doctype, name, text = args["doctype"], args["name"], args["text"]
	if not isinstance(text, str) or not text.strip() or len(text) > COMMENT_MAX_CHARS:
		raise Refused("invalid_arguments", "text")
	# reading a document is what Frappe asks for a comment; it does not change the document
	doc = _document(doctype, user, name, "read")
	payload = {"doctype": doctype, "name": doc.name, "text": text}
	return Plan(doctype, doc.name, payload, text=text, modified=str(doc.modified))


def _old_value(doc, df, user: str) -> object:
	raw = doc.get(df.fieldname)
	if raw is None:
		return ""
	if df.fieldtype == "Link" and raw and not targets.link_ok(df.options, str(raw), user):
		return LINK_MASK
	return raw if isinstance(raw, int | float) else str(raw)


def _values(meta, raw: object, user: str, *, new: bool) -> dict:
	"""Checked and normalized {fieldname: value}. Unknown and forbidden fields look the same."""
	if not isinstance(raw, dict) or not raw or len(raw) > MAX_FIELDS:
		raise Refused("invalid_arguments", "changes")
	writable = targets.writable_fields(meta, user, new=new)
	# rows of an existing document are not changed: a partial list would delete the others
	tables = targets.writable_tables(meta, user) if new else {}
	out = {}
	for fieldname, value in raw.items():
		if table := tables.get(fieldname):
			out[fieldname] = rows.normalize_rows(meta, table, value, user)
			continue
		df = writable.get(fieldname)
		if df is None:
			raise Refused("field_not_available", str(fieldname))
		try:
			out[fieldname] = normalize(value, df.fieldtype, df.options)
		except BadValue as exc:
			raise Refused("invalid_arguments", fieldname) from exc
		if out[fieldname] and not targets.reference_ok(df, out[fieldname], raw, user):
			raise Refused("invalid_arguments", fieldname)
	return out


def _change(meta, name: str, value: object, doc, user: str) -> dict:
	df = meta.get_field(name)
	if df.fieldtype == "Table":
		return rows.preview(df, value)
	return {
		"fieldname": name,
		"label": df.label or name,
		"old": _old_value(doc, df, user) if doc else "",
		"new": value,
		"fieldtype": df.fieldtype,
	}


def _changes(meta, values: dict, doc, user: str) -> list[dict]:
	return [_change(meta, name, value, doc, user) for name, value in values.items()]


def _apply(doc, meta, values: dict) -> None:
	for fieldname, value in values.items():
		df = meta.get_field(fieldname)
		if df.fieldtype == "Table":
			rows.apply(doc, df, value)
		else:
			doc.set(fieldname, stored(value, df.fieldtype))


def _update(args: dict, user: str) -> Plan:
	doctype, name = args["doctype"], args["name"]
	meta = targets.open_target(doctype, user)
	doc = targets.load(doctype, name, "write")
	if doc.docstatus != 0:
		raise Refused("submitted")
	values = _values(meta, args["changes"], user, new=False)
	for fieldname in values:
		if targets.types_a_reference(doc, fieldname):
			raise Refused("field_not_available", fieldname)
	changes = _changes(meta, values, doc, user)
	modified = str(doc.modified)
	_apply(doc, meta, values)
	doc.check_permission("write")  # User Permissions on the new link values
	payload = {"doctype": doctype, "name": doc.name, "changes": values}
	return Plan(doctype, doc.name, payload, changes, modified=modified)


def _draft(args: dict, user: str) -> Plan:
	doctype = args["doctype"]
	meta = targets.open_target(doctype, user)
	frappe.has_permission(doctype, "create", user=user, throw=True)
	values = _values(meta, args["values"], user, new=True)
	doc = frappe.new_doc(doctype)
	_apply(doc, meta, values)
	doc.check_permission("create")
	payload = {"doctype": doctype, "values": values}
	return Plan(doctype, "", payload, _changes(meta, values, None, user))


CHECKS = {"add_comment": _comment, "update_document": _update, "create_draft": _draft}
# the only argument of a tool that a person may edit before approval
EDITABLE_KEY = {"add_comment": "text", "update_document": "changes", "create_draft": "values"}


def check(tool: str, args: dict, user: str) -> Plan:
	"""Raises Refused. `user` must be the session user: Frappe masks and permlevels hang on the session."""
	if user != frappe.session.user or tool not in CHECKS:
		raise Refused("not_found_or_denied")
	if has_placeholder(args):
		raise Refused("redacted_value")
	try:
		return CHECKS[tool](args, user)
	except (frappe.PermissionError, frappe.DoesNotExistError) as exc:
		raise Refused("not_found_or_denied") from exc


def _run_comment(plan: Plan) -> str:
	user = frappe.session.user
	frappe_add_comment(
		plan.doctype, plan.name, as_html(plan.payload["text"]), user, frappe.utils.get_fullname(user)
	)
	return plan.name


def _run_update(plan: Plan) -> str:
	doc = targets.load(plan.doctype, plan.name, "write", for_update=True)
	# the lock makes this read current: nobody can change the document between here and the save
	if doc.docstatus != 0 or str(doc.modified) != plan.modified:
		raise Refused("stale")
	_apply(doc, doc.meta, plan.payload["changes"])
	doc.save()
	return doc.name


def _run_draft(plan: Plan) -> str:
	doc = frappe.new_doc(plan.doctype)
	_apply(doc, doc.meta, plan.payload["values"])
	doc.docstatus = 0
	doc.insert()
	return doc.name


RUNNERS = {"add_comment": _run_comment, "update_document": _run_update, "create_draft": _run_draft}


def rehearse(tool: str, plan: Plan) -> None:
	"""Raises Refused for a new draft that would not save. Only asked when proposing: at approval the
	real save checks, and the user sees its own message."""
	if tool == "create_draft":
		doc = frappe.new_doc(plan.doctype)
		_apply(doc, doc.meta, plan.payload["values"])
		rehearsal.check_draft(doc, frappe.session.user)


def execute(tool: str, plan: Plan) -> str:
	"""Write with the rights of the session user. Returns the name of the document."""
	return RUNNERS[tool](plan)
