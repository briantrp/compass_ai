from __future__ import annotations

# Decision 4: the shared helpers live in helpers.py; this module only re-exports them.
from compass_ai.tests.helpers import as_user, make_user

__all__ = ["as_user", "make_test_doctypes", "make_user"]

# P09: custom test DocTypes for the field access tests (custom=1, created in tests only)
ROLE_BASE = "Compass Test Base"
ROLE_PRIV = "Compass Test Privileged"
# not prefixed "Compass ": block_share forbids sharing for that prefix
PARENT = "Fieldtest Doc"
CHILD = "Fieldtest Item"
TARGET = "Fieldtest Target"


def _ensure_role(role: str) -> None:
	import frappe

	if not frappe.db.exists("Role", role):
		frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
			ignore_permissions=True
		)


def _ensure_doctype(name: str, fields: list[dict], **extra) -> None:
	import frappe

	if frappe.db.exists("DocType", name):
		return
	frappe.get_doc(
		{
			"doctype": "DocType",
			"name": name,
			"module": "Compass AI",
			"custom": 1,
			"fields": fields,
			**extra,
		}
	).insert(ignore_permissions=True)


def make_test_doctypes() -> dict[str, str]:
	"""Create (once) a parent with a permlevel 1 field, a secret field, a link and a child table."""
	for role in (ROLE_BASE, ROLE_PRIV):
		_ensure_role(role)
	perms = [
		{"role": ROLE_BASE, "read": 1, "write": 1, "create": 1, "permlevel": 0},
		{"role": ROLE_PRIV, "read": 1, "write": 1, "permlevel": 0},
		{"role": ROLE_PRIV, "read": 1, "write": 1, "permlevel": 1},
	]
	_ensure_doctype(
		TARGET,
		[{"fieldname": "title", "fieldtype": "Data", "label": "Title", "reqd": 1}],
		autoname="field:title",
		permissions=[{"role": ROLE_PRIV, "read": 1, "write": 1, "create": 1}],
	)
	_ensure_doctype(
		CHILD,
		[{"fieldname": "description", "fieldtype": "Data", "label": "Description"}],
		istable=1,
	)
	_ensure_doctype(
		PARENT,
		[
			{"fieldname": "title", "fieldtype": "Data", "label": "Title"},
			{"fieldname": "secret_note", "fieldtype": "Data", "label": "Secret note", "permlevel": 1},
			{"fieldname": "api_secret", "fieldtype": "Password", "label": "Api secret"},
			{"fieldname": "blocked_field", "fieldtype": "Data", "label": "Blocked field"},
			{"fieldname": "target", "fieldtype": "Link", "label": "Target", "options": TARGET},
			{"fieldname": "items", "fieldtype": "Table", "label": "Items", "options": CHILD},
		],
		permissions=perms,
	)
	return {"parent": PARENT, "child": CHILD, "target": TARGET, "base": ROLE_BASE, "priv": ROLE_PRIV}
