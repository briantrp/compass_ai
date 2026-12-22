"""Proposals: create, approve, reject, expire. No commit here: the request or the job owns the
transaction."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import now_datetime, strip_html

from compass_ai import audit, restrictions
from compass_ai.actions import plans, store
from compass_ai.actions.targets import Refused
from compass_ai.actions.values import coerce_input
from compass_ai.extensions import run_policies
from compass_ai.tools import registry
from compass_ai.types import ToolContext, ToolResult

SAVEPOINT = "compass_action"
HOOK_SAVEPOINT = "compass_action_hook"
DECIDED_HOOK = "compass_action_decided"
ERROR_MAX_CHARS = 500
WAITING = {"status": "waiting_approval", "changed": False}


def propose(tool: str, args: dict, ctx: ToolContext) -> ToolResult:
	"""Called by the registry after its own checks. Nothing but the proposal row is written."""
	try:
		plan = plans.check(tool, args, ctx.user)
		plans.rehearse(tool, plan)
	except Refused as exc:
		frappe.clear_messages()  # Frappe's permission popup must not reach the request or job log
		text = registry.ERROR_TEXTS[exc.code].format(field=exc.field)
		return ToolResult(False, text, exc.code)
	keys = {"message": ctx.message, "agent_run": ctx.agent_run}
	name = store.find_pending(tool, plan, **keys)
	if name is None:
		name = store.insert(tool, plan, conversation=ctx.conversation, **keys)
		_audit(audit.TOOL_ACTION_PROPOSED, name, tool, plan.doctype, plan.name, list(_fields(plan)))
	return ToolResult(True, dict(WAITING), action=name)


def _fields(plan: plans.Plan) -> list[str]:
	return [c["fieldname"] for c in plan.changes]


def _audit(action: str, name: str, tool: str, doctype: str, docname: str, fields: list[str]) -> None:
	# names and field names only, never a value
	details = {"tool": tool, "doctype": doctype, "name": docname, "fields": fields}
	audit.emit_audit(action, store.DOCTYPE, name, details)


def _decided(name: str, action: str) -> dict:
	"""Audit, then tell the hooks. A failing hook must not undo the decision."""
	row = store.get_own(name)
	fields = [c["fieldname"] for c in json.loads(row.preview or "{}").get("changes", [])]
	_audit(action, name, row.tool, row.reference_doctype, row.reference_name or "", fields)
	result = store.present(row)
	for path in frappe.get_hooks(DECIDED_HOOK):
		frappe.db.savepoint(HOOK_SAVEPOINT)
		try:
			frappe.get_attr(path)(dict(result))
		except Exception as exc:  # consumer code
			frappe.db.rollback(save_point=HOOK_SAVEPOINT)
			frappe.logger("compass_ai").warning("action hook failed: %s %s", path, type(exc).__name__)
	return result


def _close(name: str, status: str, action: str, **values) -> dict:
	store.update(name, status=status, decided_on=now_datetime(), **values)
	return _decided(name, action)


def _require_writes_on() -> None:
	"""The site switches say nothing about this proposal: refuse and leave it open, never close it."""
	if registry.writes_enabled():
		return
	if not frappe.get_cached_doc("Compass Settings").get("enabled"):
		frappe.throw(_("Compass is switched off on this site."), frappe.ValidationError)
	frappe.throw(_("Write actions are switched off on this site."), frappe.ValidationError)


def _recheck(row, args: dict) -> plans.Plan:
	"""Everything about this proposal that held when it was made, checked again for the approver."""
	spec = registry.catalog().get(row.tool)
	if spec is None or not registry.is_enabled(spec) or row.tool in restrictions.denied_tools(row.owner):
		raise Refused("tool_disabled")
	if run_policies(row.owner, row.tool, json.loads(json.dumps(args))) != "allow":
		raise Refused("policy_denied")
	return plans.check(row.tool, args, row.owner)


def _edited_args(row, args: dict, payload: object) -> dict:
	"""A person may change values and drop fields, never the target or add fields."""
	key = plans.EDITABLE_KEY[row.tool]
	if not isinstance(payload, dict) or set(payload) != {key}:
		raise Refused("invalid_arguments", key)
	value = payload[key]
	if isinstance(args[key], dict) and not (isinstance(value, dict) and set(value) <= set(args[key])):
		raise Refused("invalid_arguments", key)
	if isinstance(value, dict):
		value = _typed(args["doctype"], value)
	return {**args, key: value}


def _typed(doctype: str, values: dict) -> dict:
	meta = frappe.get_meta(doctype)
	return {name: coerce_input(value, meta.get_field(name).fieldtype) for name, value in values.items()}


def user_error(code: str, field: str = "") -> str:
	"""Translated text of a refused proposal, for the person who decides."""
	texts = {
		"tool_disabled": _("This action is switched off."),
		"policy_denied": _("A policy refused this action."),
		"not_found_or_denied": _("Not found or not permitted."),
		"field_not_available": _("The field {0} is not available.").format(field),
		"invalid_arguments": _("The value of {0} is not valid.").format(field),
		"redacted_value": _("The proposal contains a redaction placeholder."),
		"submitted": _("Submitted or cancelled documents cannot be changed."),
		"stale": _("The document changed after the proposal was made. Ask again."),
	}
	return texts.get(code, _("The action failed."))


def _failure_text(exc: Exception) -> str:
	if isinstance(exc, Refused):
		return user_error(exc.code, exc.field)
	if isinstance(exc, frappe.PermissionError):
		return user_error("not_found_or_denied")
	if isinstance(exc, frappe.TimestampMismatchError):
		return user_error("stale")
	if isinstance(exc, frappe.ValidationError):
		# Frappe shows these texts to the same user in the form
		return strip_html(str(exc))[:ERROR_MAX_CHARS] or user_error("")
	frappe.logger("compass_ai").warning("action failed: %s", type(exc).__name__)
	return user_error("")


def _checked_plan(row, payload: object) -> plans.Plan | str:
	"""The plan to execute, or the error text that closes the action. A bad edit raises instead."""
	args = json.loads(row.payload)
	try:
		plan = _recheck(row, args)
		if row.tool != "create_draft" and plan.modified != row.doc_modified:
			raise Refused("stale")
	except Exception as exc:  # any failed check closes the proposal
		return _failure_text(exc)
	if payload is None:
		return plan
	try:
		return _recheck(row, _edited_args(row, args, payload))
	except Refused as exc:
		frappe.throw(user_error(exc.code, exc.field), frappe.ValidationError)


def approve(name: str, payload: dict | None = None) -> dict:
	"""Execute once. The row lock makes a second approval wait and then find a decided action."""
	row = store.lock_own(name)
	if row.status != "pending":
		frappe.throw(_("This proposal was already decided."), frappe.ValidationError)
	if store.is_overdue(row):
		return _close(name, "expired", audit.TOOL_ACTION_EXPIRED)
	_require_writes_on()
	plan = _checked_plan(row, payload)
	if isinstance(plan, str):
		frappe.clear_messages()
		return _close(name, "failed", audit.TOOL_ACTION_FAILED, error=plan)
	store.update_plan(name, plan)
	# set before the write: if a controller of another app commits, this action still runs only once
	store.update(name, status="approved")
	_audit(audit.TOOL_ACTION_APPROVED, name, row.tool, plan.doctype, plan.name, _fields(plan))
	frappe.db.savepoint(SAVEPOINT)
	try:
		docname = plans.execute(row.tool, plan)
	except Exception as exc:  # foreign controllers run inside; the action records the outcome
		frappe.db.rollback(save_point=SAVEPOINT)
		error = _failure_text(exc)
		frappe.clear_messages()
		return _close(name, "failed", audit.TOOL_ACTION_FAILED, error=error)
	return _close(name, "executed", audit.TOOL_ACTION_EXECUTED, reference_name=docname)


def reject(name: str) -> dict:
	row = store.lock_own(name)
	if row.status != "pending":
		frappe.throw(_("This proposal was already decided."), frappe.ValidationError)
	return _close(name, "rejected", audit.TOOL_ACTION_REJECTED)


def expire_pending() -> None:
	"""Daily job. Each action is closed as its owner, so hooks and audit see the right user."""
	due = frappe.get_all(  # system job over all users, names only
		store.DOCTYPE, filters={"status": "pending", "expires_on": ("<", now_datetime())}, pluck="name"
	)
	previous = frappe.session.user
	try:
		for name in due:
			owner = frappe.db.get_value(store.DOCTYPE, name, "owner")
			frappe.set_user(owner)
			if store.lock_own(name).status == "pending":
				_close(name, "expired", audit.TOOL_ACTION_EXPIRED)
	finally:
		frappe.set_user(previous)
