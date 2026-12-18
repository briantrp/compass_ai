"""Money, numbers, dates and times in tool results follow the System Settings of the site."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.field_access import as_text
from compass_ai.tests.factories import _ensure_doctype
from compass_ai.tests.helpers import as_user
from compass_ai.tests.tool_fixtures import (
	ROLE_READER,
	USER_A,
	make_tool_doctypes,
	make_tool_users,
)
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context

LINE = "Toolfix Money Line"
MONEY = "Toolfix Money"
SETTINGS = ("number_format", "date_format", "time_format", "float_precision", "currency_precision")
AMOUNT = 1234567.5


def make_money_doctypes() -> None:
	_ensure_doctype(
		LINE,
		[
			{"fieldname": "price", "fieldtype": "Currency", "label": "Price", "options": "currency"},
			{"fieldname": "currency", "fieldtype": "Link", "label": "Currency", "options": "Currency"},
		],
		istable=1,
	)
	_ensure_doctype(
		MONEY,
		[
			{"fieldname": "title", "fieldtype": "Data", "label": "Title", "in_list_view": 1},
			{"fieldname": "currency", "fieldtype": "Link", "label": "Currency", "options": "Currency"},
			{
				"fieldname": "total",
				"fieldtype": "Currency",
				"label": "Total",
				"options": "currency",
				"in_list_view": 1,
			},
			{"fieldname": "qty", "fieldtype": "Float", "label": "Qty", "precision": "3"},
			{"fieldname": "due", "fieldtype": "Date", "label": "Due"},
			{"fieldname": "lines", "fieldtype": "Table", "label": "Lines", "options": LINE},
		],
		title_field="title",
		permissions=[{"role": ROLE_READER, "read": 1}],
	)


@contextmanager
def site_format(**values: str) -> Iterator[None]:
	"""Set System Settings, restore them afterwards (Frappe caches formats per request)."""
	settings = frappe.get_doc("System Settings")
	before = {key: settings.get(key) for key in SETTINGS}

	def apply(data: dict) -> None:
		doc = frappe.get_doc("System Settings")
		doc.update(data)
		doc.flags.ignore_permissions = True
		doc.flags.ignore_mandatory = True  # the test site has no language or time zone set
		doc.save()
		frappe.db.commit()  # the registry runs tools read-only and needs a clean transaction
		frappe.clear_cache()
		for attr in ("user_date_format", "user_time_format", "field_currency"):
			setattr(frappe.local, attr, None)

	apply(values)
	try:
		yield
	finally:
		apply(before)


class TestNumberFormat(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_tool_doctypes()
		make_tool_users()
		make_money_doctypes()
		# the symbol is Frappe's rule (Currency record), the test must not hard-code it
		cls.symbol = frappe.db.get_value("Currency", "CHF", "symbol") or "CHF"
		cls.name = (
			frappe.get_doc(
				{
					"doctype": MONEY,
					"title": "Invoice",
					"currency": "CHF",
					"total": AMOUNT,
					"qty": 2.5,
					"due": "2026-12-24",
					"lines": [{"price": 99.9, "currency": "CHF"}],
				}
			)
			.insert(ignore_permissions=True)
			.name
		)
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		frappe.db.delete(MONEY)
		frappe.db.commit()
		super().tearDownClass()

	def setUp(self):
		frappe.db.rollback()
		registry.clear_catalog_cache()

	def call(self, tool: str, args: dict):
		with as_user(USER_A):
			ctx = new_tool_context(USER_A, "c", "m", frozenset())
			result = registry.call(tool, json.dumps(args), ctx)
			self.assertTrue(result.ok, (result.error_code, result.data))
			return result.data

	def test_swiss_format(self):
		with site_format(
			number_format="#'###.##", date_format="dd.mm.yyyy", float_precision="3", currency_precision="2"
		):
			row = self.call("search_records", {"doctype": MONEY})["rows"][0]
			self.assertEqual(row["total"], f"{self.symbol} 1'234'567.50")
			self.assertEqual(row["_raw"], {"total": AMOUNT})
			self.assertNotIn("currency", row)  # selected for the symbol only
			rec = self.call("get_record", {"doctype": MONEY, "name": self.name})
			self.assertEqual(rec["fields"]["total"], f"{self.symbol} 1'234'567.50")
			self.assertEqual(rec["fields"]["qty"], "2.50")  # fmt_money trims unused third decimal
			self.assertEqual(rec["fields"]["due"], "24.12.2026")
			self.assertEqual(rec["_raw"], {"total": AMOUNT})
			self.assertEqual(rec["tables"]["lines"]["rows"][0]["price"], f"{self.symbol} 99.90")

	def test_german_format(self):
		with site_format(number_format="#.###,##", date_format="dd.mm.yyyy", currency_precision="2"):
			rec = self.call("get_record", {"doctype": MONEY, "name": self.name})
			self.assertEqual(rec["fields"]["total"], f"{self.symbol} 1.234.567,50")
			self.assertEqual(rec["tables"]["lines"]["rows"][0]["price"], f"{self.symbol} 99,90")

	def test_requested_fields_and_context_text(self):
		with site_format(number_format="#'###.##", currency_precision="2"):
			rows = self.call("search_records", {"doctype": MONEY, "fields": ["total"]})["rows"]
			self.assertEqual(rows[0]["total"], f"{self.symbol} 1'234'567.50")
			with as_user(USER_A):
				from compass_ai import field_access

				text = as_text(field_access.snapshot(MONEY, self.name, USER_A))
			self.assertIn(f"Total: {self.symbol} 1'234'567.50", text)
