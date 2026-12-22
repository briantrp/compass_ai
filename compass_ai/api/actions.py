"""Approval of write proposals. Cookie session, role Compass User, only the owner of the proposal."""

from __future__ import annotations

import json

import frappe
from frappe import _

from compass_ai.actions import service, store
from compass_ai.api import guards
from compass_ai.constants import ROLE_USER

STATUSES = ("pending", "approved", "rejected", "executed", "failed", "expired")


def _require() -> None:
	guards.require_session()
	guards.require_role(ROLE_USER)


@frappe.whitelist(methods=["GET"])
def list_actions(
	conversation: str | None = None, agent_run: str | None = None, status: str | None = None
) -> list[dict]:
	"""Own proposals, newest first."""
	_require()
	filters: dict = {"owner": frappe.session.user}  # explicit: Administrator would otherwise see all
	if conversation:
		filters["conversation"] = str(conversation)
	if agent_run:
		filters["agent_run"] = str(agent_run)
	if status:
		if status not in STATUSES:
			frappe.throw(_("Unknown status."), frappe.ValidationError)
		filters["status"] = status
	names = frappe.get_list(
		store.DOCTYPE,
		filters=filters,
		pluck="name",
		order_by="creation desc, name desc",
		limit=store.LIST_MAX,
	)
	return [store.present(store.get_own(name)) for name in names]


@frappe.whitelist(methods=["GET"])
def get_action(name: str) -> dict:
	_require()
	return store.present(store.get_own(str(name)))


@frappe.whitelist(methods=["POST"])
def approve(name: str, payload: str | dict | None = None) -> dict:
	"""`payload` holds the edited values: {"text"}, {"changes"} or {"values"}."""
	_require()
	if isinstance(payload, str):
		try:
			payload = json.loads(payload) if payload else None
		except ValueError:
			frappe.throw(_("The edited values are not valid."), frappe.ValidationError)
	return service.approve(str(name), payload)


@frappe.whitelist(methods=["POST"])
def reject(name: str) -> dict:
	_require()
	return service.reject(str(name))
