"""API-07: request a summary of one document. Whitelisted, POST only, cookie session."""

from __future__ import annotations

from typing import NoReturn

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from compass_ai import providers, usage
from compass_ai.api import guards
from compass_ai.constants import ROLE_USER
from compass_ai.exceptions import BudgetExceeded
from compass_ai.summary import next_steps, service


def _reject(code: str, message: str) -> NoReturn:
	frappe.throw(guards.coded(code, message), frappe.ValidationError)  # 417, short code first


def _checked_user(doctype: str, name: str) -> str:
	"""Same gate for both jobs: session, role, AI on, DocType enabled (same blocklist), read right, budget."""
	guards.require_session()
	guards.require_role(ROLE_USER)
	user = frappe.session.user
	state = providers.ai_state()
	if state.kind != "active":
		_reject("ai_off", _("AI is off: {0}.").format(state.kind))
	if not service.is_summary_enabled(doctype):
		_reject("not_enabled", _("Summaries are not enabled for this document type."))
	if not service.may_read(doctype, name, user):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	try:
		usage.check_budget(user)
	except BudgetExceeded:
		_reject("limit_reached", _("Your daily AI limit is reached. It resets tomorrow."))
	return user


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=60, ip_based=False, user_based=True)
def request(doctype: str, name: str) -> dict[str, str]:
	return service.enqueue_summary(doctype, name, _checked_user(doctype, name))


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=60, ip_based=False, user_based=True)
def request_next_steps(doctype: str, name: str) -> dict[str, str]:
	return next_steps.enqueue_next_steps(doctype, name, _checked_user(doctype, name))
