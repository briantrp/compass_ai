"""Test DocTypes, roles and two users for the built-in read tool tests (P17).
Names avoid the prefix "Compass " because the tools block it."""

from __future__ import annotations

import frappe

from compass_ai.tests.factories import _ensure_doctype, _ensure_role
from compass_ai.tests.helpers import make_user

ITEM = "Toolfix Item"
PARTY = "Toolfix Party"
LINE = "Toolfix Line"
ROLE_READER = "Toolfix Reader"
ROLE_LEVEL1 = "Toolfix Level1"
USER_A = "toolfix-a@example.com"  # reader plus level 1
USER_B = "toolfix-b@example.com"  # reader, user permission on party one only
USER_C = "toolfix-c@example.com"  # no role
PARTY_ONE, PARTY_TWO = "Toolfix Party One", "Toolfix Party Two"


def make_tool_doctypes() -> None:
	for role in (ROLE_READER, ROLE_LEVEL1):
		_ensure_role(role)
	_ensure_doctype(
		PARTY,
		[{"fieldname": "title", "fieldtype": "Data", "label": "Title", "reqd": 1}],
		autoname="field:title",
		permissions=[{"role": ROLE_READER, "read": 1}],
	)
	_ensure_doctype(LINE, [{"fieldname": "text", "fieldtype": "Data", "label": "Text"}], istable=1)
	_ensure_doctype(
		ITEM,
		[
			{"fieldname": "title", "fieldtype": "Data", "label": "Title", "in_list_view": 1},
			{"fieldname": "note", "fieldtype": "Text", "label": "Note"},
			{"fieldname": "secret", "fieldtype": "Data", "label": "Secret", "permlevel": 1},
			{"fieldname": "token", "fieldtype": "Password", "label": "Token"},
			{
				"fieldname": "party",
				"fieldtype": "Link",
				"label": "Party",
				"options": PARTY,
				"in_list_view": 1,
			},
			# ignore_user_permissions: B can see the item but not open this party
			{
				"fieldname": "other_party",
				"fieldtype": "Link",
				"label": "Other party",
				"options": PARTY,
				"ignore_user_permissions": 1,
			},
			{"fieldname": "lines", "fieldtype": "Table", "label": "Lines", "options": LINE},
		],
		title_field="title",
		permissions=[
			{"role": ROLE_READER, "read": 1, "share": 1, "permlevel": 0},
			# Frappe demands a level 0 row before it accepts level 1
			{"role": ROLE_LEVEL1, "read": 1, "permlevel": 0},
			{"role": ROLE_LEVEL1, "read": 1, "permlevel": 1},
		],
	)


def make_tool_users() -> None:
	make_user(USER_A, (ROLE_READER, ROLE_LEVEL1))
	make_user(USER_B, (ROLE_READER,))
	make_user(USER_C, ())
	for party in (PARTY_ONE, PARTY_TWO):
		if not frappe.db.exists(PARTY, party):
			frappe.get_doc({"doctype": PARTY, "title": party}).insert(ignore_permissions=True)
	if not frappe.db.exists("User Permission", {"user": USER_B, "allow": PARTY}):
		frappe.get_doc(
			{"doctype": "User Permission", "user": USER_B, "allow": PARTY, "for_value": PARTY_ONE}
		).insert(ignore_permissions=True)


def make_item(title: str, party: str, **extra) -> str:
	doc = frappe.get_doc({"doctype": ITEM, "title": title, "party": party, **extra})
	doc.insert(ignore_permissions=True)
	return doc.name


def drop_tool_data() -> None:
	"""Remove rows, users and permissions; the DocTypes stay (cheap to reuse, hidden from users)."""
	for dt in (ITEM, PARTY):
		frappe.db.delete(dt)
	frappe.db.delete("DocShare", {"share_doctype": ITEM})
	frappe.db.delete("User Permission", {"user": USER_B, "allow": PARTY})
	frappe.db.delete("Comment", {"reference_doctype": ITEM})
	for user in (USER_A, USER_B, USER_C):
		if frappe.db.exists("User", user):
			frappe.delete_doc("User", user, force=True, ignore_permissions=True)
	frappe.db.commit()
