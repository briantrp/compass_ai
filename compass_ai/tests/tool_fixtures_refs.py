"""DocTypes that point at a party through a dynamic link and through a child row, and one whose child
rows take their currency from the parent. Builds on the users and roles of tool_fixtures."""

from __future__ import annotations

import frappe

from compass_ai.tests.factories import _ensure_doctype
from compass_ai.tests.tool_fixtures import PARTY, ROLE_READER

REF = "Toolfix Ref"
REF_LINE = "Toolfix Ref Line"
BILL = "Toolfix Bill"
BILL_LINE = "Toolfix Bill Line"


def make_ref_doctypes() -> None:
	read = [{"role": ROLE_READER, "read": 1}]
	_ensure_doctype(
		REF_LINE,
		[{"fieldname": "party", "fieldtype": "Link", "label": "Party", "options": PARTY}],
		istable=1,
	)
	_ensure_doctype(
		REF,
		[
			{"fieldname": "ref_type", "fieldtype": "Link", "label": "Type", "options": "DocType"},
			{"fieldname": "ref_name", "fieldtype": "Dynamic Link", "label": "Name", "options": "ref_type"},
			{"fieldname": "lines", "fieldtype": "Table", "label": "Lines", "options": REF_LINE},
		],
		permissions=read,
	)
	_ensure_doctype(
		BILL_LINE,
		[
			{"fieldname": "rate", "fieldtype": "Currency", "label": "Rate", "options": "party_currency"},
			{"fieldname": "factor", "fieldtype": "Float", "label": "Factor", "options": "party_currency"},
		],
		istable=1,
	)
	_ensure_doctype(
		BILL,
		[
			{
				"fieldname": "party_currency",
				"fieldtype": "Link",
				"label": "Party currency",
				"options": "Currency",
			},
			{"fieldname": "lines", "fieldtype": "Table", "label": "Lines", "options": BILL_LINE},
		],
		permissions=read,
	)
	frappe.cache.delete_value("linked_doctypes")


def make_ref(**values) -> str:
	return frappe.get_doc({"doctype": REF, **values}).insert(ignore_permissions=True).name


def make_bill() -> str:
	values = {"party_currency": "EUR", "lines": [{"rate": 5, "factor": 2.5}]}
	return frappe.get_doc({"doctype": BILL, **values}).insert(ignore_permissions=True).name


def drop_ref_data() -> None:
	for doctype in (REF, REF_LINE, BILL, BILL_LINE):
		frappe.db.delete(doctype)
	frappe.db.commit()
