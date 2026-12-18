"""Order DocType with money, dates, a status, a level 1 field and change tracking, for the tools that
count, group, link and show timelines. Builds on the users and roles of tool_fixtures."""

from __future__ import annotations

import frappe

from compass_ai.tests.factories import _ensure_doctype
from compass_ai.tests.tool_fixtures import PARTY, ROLE_LEVEL1, ROLE_READER

ORDER = "Toolfix Order"
REPORT = "Toolfix Order Report"
OPEN_REPORT = "Toolfix Database Query"


def make_order_doctype() -> None:
	_ensure_doctype(
		ORDER,
		[
			{"fieldname": "title", "fieldtype": "Data", "label": "Title", "in_list_view": 1},
			{
				"fieldname": "customer",
				"fieldtype": "Link",
				"label": "Customer",
				"options": PARTY,
				"in_list_view": 1,
			},
			{
				"fieldname": "status",
				"fieldtype": "Select",
				"label": "Status",
				"options": "Draft\nOpen\nClosed",
			},
			{"fieldname": "posting_date", "fieldtype": "Date", "label": "Posting date"},
			{"fieldname": "currency", "fieldtype": "Link", "label": "Currency", "options": "Currency"},
			{
				"fieldname": "amount",
				"fieldtype": "Currency",
				"label": "Amount",
				"options": "currency",
				"in_list_view": 1,
			},
			{"fieldname": "qty", "fieldtype": "Int", "label": "Quantity"},
			{
				"fieldname": "margin",
				"fieldtype": "Currency",
				"label": "Margin",
				"options": "currency",
				"permlevel": 1,
			},
			{"fieldname": "note", "fieldtype": "Text", "label": "Note"},
			{"fieldname": "token", "fieldtype": "Password", "label": "Token"},
		],
		title_field="title",
		track_changes=1,
		permissions=[
			{"role": ROLE_READER, "read": 1, "report": 1, "permlevel": 0},
			{"role": ROLE_LEVEL1, "read": 1, "report": 1, "permlevel": 0},
			{"role": ROLE_LEVEL1, "read": 1, "permlevel": 1},
		],
	)


def make_order(title: str, customer: str, amount: float, **extra) -> str:
	values = {"currency": "CHF", "status": "Open", "posting_date": "2026-12-05", "qty": 1, **extra}
	doc = frappe.get_doc({"doctype": ORDER, "title": title, "customer": customer, "amount": amount, **values})
	doc.insert(ignore_permissions=True)
	return doc.name


def make_builder_report() -> None:
	import json

	if frappe.db.exists("Report", REPORT):
		return
	settings = {
		"filters": [[ORDER, "status", "=", "Open", False]],
		"fields": [["title", ORDER], ["customer", ORDER], ["amount", ORDER], ["margin", ORDER]],
	}
	frappe.get_doc(
		{
			"doctype": "Report",
			"report_name": REPORT,
			"ref_doctype": ORDER,
			"report_type": "Report Builder",
			"is_standard": "No",
			"json": json.dumps(settings),
		}
	).insert(ignore_permissions=True)


def make_database_query_report() -> None:
	"""A Query Report that exists only in the database: the tools must refuse to run it."""
	if frappe.db.exists("Report", OPEN_REPORT):
		return
	frappe.get_doc(
		{
			"doctype": "Report",
			"report_name": OPEN_REPORT,
			"ref_doctype": ORDER,
			"report_type": "Query Report",
			"is_standard": "No",
			"query": f"select name from `tab{ORDER}`",
		}
	).insert(ignore_permissions=True)


def drop_order_data() -> None:
	for report in (REPORT, OPEN_REPORT):
		if frappe.db.exists("Report", report):
			frappe.delete_doc("Report", report, force=True, ignore_permissions=True)
	frappe.db.delete(ORDER)
	frappe.db.delete("Version", {"ref_doctype": ORDER})
	frappe.db.delete("Comment", {"reference_doctype": ORDER})
	frappe.db.delete("ToDo", {"description": ["like", "Toolfix%"]})
	frappe.db.commit()
