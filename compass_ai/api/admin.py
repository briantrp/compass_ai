"""Admin methods for the settings pages. Every method: cookie session, role Compass Admin."""

from __future__ import annotations

from dataclasses import asdict

import frappe
from frappe.rate_limiter import rate_limit

from compass_ai import admin_service, audit_store, ops
from compass_ai.api.guards import require_role, require_session
from compass_ai.tools.listing import list_items

TEST_RATE_LIMIT = 10
TEST_RATE_SECONDS = 60


@frappe.whitelist(methods=["GET"])
def list_apps() -> dict:
	require_session()
	require_role("Compass Admin")
	return {"items": [asdict(i) for i in admin_service.list_apps()]}


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=TEST_RATE_LIMIT, seconds=TEST_RATE_SECONDS, ip_based=False, user_based=True)
def test_provider(provider: str) -> dict:
	require_session()
	require_role("Compass Admin")
	return asdict(admin_service.test_provider(provider))


@frappe.whitelist(methods=["POST"])
def approve_private_address(provider: str, address: str, approve: bool = True) -> dict:
	require_session()
	require_role("Compass Admin")
	return admin_service.set_private_approval(provider, address, frappe.utils.cint(approve) == 1)


@frappe.whitelist(methods=["GET"])
def ops_overview(days: int = 14, start: int = 0, page_length: int = 100) -> dict:
	require_session()
	require_role("Compass Admin")
	return ops.overview(days, start, page_length)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=3, seconds=3600, ip_based=False, user_based=True)
def confirm_reindex(signature: str) -> dict:
	require_session()
	require_role("Compass Admin")
	ops.request_reindex(signature)
	return {"ok": True}


@frappe.whitelist(methods=["GET"])
def list_tools_skills() -> dict:
	require_session()
	require_role("Compass Admin")
	return {"items": list_items()}


@frappe.whitelist(methods=["GET"])
def list_audit_events(
	action: str = "",
	user: str = "",
	entity: str = "",
	from_date: str = "",
	to_date: str = "",
	start: int = 0,
	page_length: int = 50,
) -> dict:
	require_session()
	require_role("Compass Admin")
	query = audit_store.AuditQuery(action, user, entity, from_date, to_date)
	return audit_store.list_events(query, start, page_length)
