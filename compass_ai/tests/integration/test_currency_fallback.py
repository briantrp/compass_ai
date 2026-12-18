"""An amount whose own currency field is empty falls back to the document currency (Sales Invoice:
outstanding_amount uses party_account_currency, grand_total uses currency)."""

from __future__ import annotations

import json

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.tests.factories import _ensure_doctype
from compass_ai.tests.helpers import as_user
from compass_ai.tests.tool_fixtures import (
	ROLE_LEVEL1,
	ROLE_READER,
	USER_A,
	USER_B,
	make_tool_doctypes,
	make_tool_users,
)
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context

INVOICE = "Toolfix Invoice"
INVOICE_LINE = "Toolfix Invoice Line"


def make_invoice_doctypes() -> None:
	_ensure_doctype(
		INVOICE_LINE,
		[
			{
				"fieldname": "rate",
				"fieldtype": "Currency",
				"label": "Rate",
				"options": "party_account_currency",
			}
		],
		istable=1,
	)
	_ensure_doctype(
		INVOICE,
		[
			{"fieldname": "title", "fieldtype": "Data", "label": "Title", "in_list_view": 1},
			# permlevel 1: user B may not read it
			{
				"fieldname": "currency",
				"fieldtype": "Link",
				"label": "Currency",
				"options": "Currency",
				"permlevel": 1,
			},
			{
				"fieldname": "party_account_currency",
				"fieldtype": "Link",
				"label": "Party currency",
				"options": "Currency",
			},
			{
				"fieldname": "grand_total",
				"fieldtype": "Currency",
				"label": "Total",
				"options": "currency",
				"permlevel": 1,
			},
			{
				"fieldname": "outstanding_amount",
				"fieldtype": "Currency",
				"label": "Outstanding",
				"options": "party_account_currency",
				"in_list_view": 1,
			},
			{"fieldname": "lines", "fieldtype": "Table", "label": "Lines", "options": INVOICE_LINE},
		],
		title_field="title",
		permissions=[
			{"role": ROLE_READER, "read": 1, "permlevel": 0},
			{"role": ROLE_LEVEL1, "read": 1, "permlevel": 0},
			{"role": ROLE_LEVEL1, "read": 1, "permlevel": 1},
		],
	)


class TestCurrencyFallback(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_tool_doctypes()
		make_tool_users()
		make_invoice_doctypes()
		cls.symbol = frappe.db.get_value("Currency", "CHF", "symbol") or "CHF"
		cls.empty = cls._make("empty", party="")
		cls.set = cls._make("set", party="CHF")
		frappe.db.commit()

	@staticmethod
	def _make(title: str, party: str) -> str:
		doc = frappe.get_doc(
			{
				"doctype": INVOICE,
				"title": title,
				"currency": "CHF",
				"party_account_currency": party,
				"grand_total": 100,
				"outstanding_amount": 15134,
				"lines": [{"rate": 5}],
			}
		)
		return doc.insert(ignore_permissions=True).name

	@classmethod
	def tearDownClass(cls):
		frappe.db.delete(INVOICE)
		frappe.db.commit()
		super().tearDownClass()

	def setUp(self):
		frappe.db.rollback()
		registry.clear_catalog_cache()
		frappe.local.field_currency = None

	def call(self, user: str, tool: str, args: dict):
		with as_user(user):
			ctx = new_tool_context(user, "c", "m", frozenset())
			result = registry.call(tool, json.dumps(args), ctx)
			self.assertTrue(result.ok, (result.error_code, result.data))
			return result.data

	def rows(self, user: str) -> dict:
		data = self.call(user, "search_records", {"doctype": INVOICE, "fields": ["outstanding_amount"]})
		return {r["name"]: r for r in data["rows"]}

	def test_empty_party_currency_uses_document_currency(self):
		rows = self.rows(USER_A)
		self.assertTrue(rows[self.empty]["outstanding_amount"].startswith(self.symbol))
		self.assertTrue(rows[self.set]["outstanding_amount"].startswith(self.symbol))

	def test_get_record_and_child_rows(self):
		rec = self.call(USER_A, "get_record", {"doctype": INVOICE, "name": self.empty})
		self.assertTrue(rec["fields"]["outstanding_amount"].startswith(self.symbol))
		self.assertTrue(rec["fields"]["grand_total"].startswith(self.symbol))
		self.assertTrue(rec["tables"]["lines"]["rows"][0]["rate"].startswith(self.symbol))

	def test_unreadable_currency_never_gives_a_symbol(self):
		rows = self.rows(USER_B)
		self.assertNotIn(self.symbol, rows[self.empty]["outstanding_amount"])
		self.assertNotIn("CHF", rows[self.empty]["outstanding_amount"])
		self.assertNotIn("currency", rows[self.empty])
		rec = self.call(USER_B, "get_record", {"doctype": INVOICE, "name": self.empty})
		self.assertNotIn(self.symbol, rec["fields"]["outstanding_amount"])
		self.assertNotIn("grand_total", rec["fields"])
