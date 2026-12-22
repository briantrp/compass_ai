from __future__ import annotations

import frappe

from compass_ai.constants import (
	DEFAULT_AUDIT_RETENTION_DAYS,
	DEFAULT_DAILY_TOKEN_LIMIT,
	DEFAULT_RETENTION_DAYS,
	ROLES,
)

DEFAULT_SETTINGS = {
	"enabled": 0,
	"retention_days": DEFAULT_RETENTION_DAYS,
	"audit_retention_days": DEFAULT_AUDIT_RETENTION_DAYS,
	"daily_token_limit": DEFAULT_DAILY_TOKEN_LIMIT,
	"rag_state": "off",
	"redact_payment_cards": 1,
	"redact_ibans": 1,
}


def ensure_roles() -> None:
	"""Create the three Compass roles. Assigning them is the admin's decision (data goes to a provider)."""
	for role in ROLES:
		if frappe.db.exists("Role", role):
			continue
		# install and migrate run without a user session and are not reachable from a model call
		frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
			ignore_permissions=True, ignore_if_duplicate=True
		)


def ensure_settings() -> None:
	"""Write defaults for values that have no row yet. Never overwrites an admin's value and runs no controller."""
	stored = frappe.db.get_singles_dict("Compass Settings")
	missing = {key: value for key, value in DEFAULT_SETTINGS.items() if key not in stored}
	if missing:
		frappe.db.set_single_value("Compass Settings", missing, update_modified=False)


# Counter and cleanup queries filter on these (design 12). Missing tables are skipped.
INDEXES: tuple[tuple[str, list[str]], ...] = (
	("Compass Conversation", ["owner", "last_message_at"]),
	("Compass Conversation", ["last_message_at"]),  # retention (P20) filters on the date only
	("Compass Message", ["conversation", "creation"]),
	("Compass Message", ["status", "creation"]),  # mark_stale_messages (P20)
	("Compass Usage Day", ["date", "user"]),  # check_budget (P14)
)


def ensure_indexes() -> None:
	"""Idempotent. `add_index` commits first, so never call this inside a write transaction."""
	for doctype, fields in INDEXES:
		if frappe.db.table_exists(doctype):
			frappe.db.add_index(doctype, fields)


def after_install() -> None:
	ensure_roles()
	ensure_settings()


def after_migrate() -> None:
	ensure_roles()
	ensure_settings()
