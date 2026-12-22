from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from compass_ai import value_format
from compass_ai.field_rules import FieldMeta
from compass_ai.tools.records import clean_rows


def _meta(name: str, fieldtype: str, options: str = "", precision: str = "") -> FieldMeta:
	return FieldMeta(name, name, fieldtype, options, 0, False, False, False, precision)


class TestCurrencyDependency(UnitTestCase):
	def test_plain_and_three_part_options(self):
		self.assertEqual(value_format.currency_dependency(_meta("a", "Currency", "currency")), "currency")
		colon = _meta("a", "Currency", "Company:company:default_currency")
		self.assertEqual(value_format.currency_dependency(colon), "company")

	def test_none_without_options_or_for_other_types(self):
		self.assertIsNone(value_format.currency_dependency(_meta("a", "Currency")))
		self.assertIsNone(value_format.currency_dependency(_meta("a", "Date", "currency")))
		self.assertIsNone(value_format.currency_dependency(_meta("a", "Currency", "a:b")))


class TestFormatForModel(UnitTestCase):
	def test_empty_values_give_empty_text(self):
		doc = frappe._dict(doctype="X", name="1")
		for raw in (None, ""):
			self.assertEqual(value_format.format_for_model(raw, _meta("a", "Currency"), doc), "")

	def test_frappe_formatter_gets_the_field_definition(self):
		doc = frappe._dict(doctype="X", name="1", currency="CHF")
		field = _meta("amount", "Currency", "currency", "2")
		with patch.object(value_format, "fmt_money", autospec=True, return_value="CHF 1'234.50") as money:
			self.assertEqual(value_format.format_for_model(1234.5, field, doc), "CHF 1'234.50")
		self.assertEqual(money.call_args.kwargs, {"precision": 2, "currency": "CHF"})

	def test_hidden_currency_field_gives_number_without_symbol(self):
		doc = frappe._dict(doctype="X", name="1")
		field = _meta("amount", "Currency", "currency", "2")
		with (
			patch.object(value_format, "format_value", autospec=True) as fv,
			patch.object(value_format, "fmt_money", autospec=True, return_value="1,234.50") as money,
		):
			self.assertEqual(value_format.format_for_model(1234.5, field, doc), "1,234.50")
		fv.assert_not_called()
		self.assertIsNone(money.call_args.kwargs.get("currency"))

	def test_raw_only_for_currency(self):
		self.assertEqual(value_format.currency_raw("61530.52", _meta("a", "Currency")), 61530.52)
		self.assertIsNone(value_format.currency_raw(5.5, _meta("a", "Float")))
		self.assertIsNone(value_format.currency_raw(None, _meta("a", "Currency")))


class TestCleanRowsFormatting(UnitTestCase):
	def test_shown_limits_output_and_raw_lists_amounts(self):
		fmetas = (_meta("amount", "Currency", "currency", "2"), _meta("currency", "Data"))
		rows = [{"name": "A", "amount": 10.5, "currency": "CHF"}]
		with patch.object(value_format, "fmt_money", autospec=True, return_value="CHF 10.50"):
			out = clean_rows(rows, fmetas, "u", "X", frozenset({"name", "amount"}))
		self.assertEqual(out, [{"name": "A", "amount": "CHF 10.50", "_raw": {"amount": 10.5}}])


class TestCurrencyFallback(UnitTestCase):
	def setUp(self):
		self.field = _meta("outstanding", "Currency", "party_account_currency", "2")
		self.doc = frappe._dict(
			doctype="X", name="1", party_account_currency="", currency="CHF", company="Acme"
		)

	def _format(self, doc, readable):
		with patch.object(value_format, "fmt_money", autospec=True, return_value="x") as money:
			value_format.format_for_model(10.0, self.field, doc, frozenset(readable))
		return money.call_args.kwargs.get("currency")

	def test_document_currency_when_readable(self):
		self.assertEqual(self._format(self.doc, {"currency"}), "CHF")

	def test_not_readable_gives_none(self):
		self.assertIsNone(self._format(self.doc, set()))
		self.assertIsNone(self._format(self.doc, {"company"}))

	def test_company_currency_when_document_currency_empty(self):
		doc = frappe._dict(self.doc, currency="")
		with patch.object(value_format.frappe, "get_cached_value", autospec=True, return_value="EUR"):
			self.assertEqual(self._format(doc, {"currency", "company"}), "EUR")
		self.assertIsNone(self._format(doc, {"currency"}))

	def test_child_row_uses_parent(self):
		row = frappe._dict(doctype="Line", name="2", parent_doc=self.doc)
		self.assertEqual(self._format(row, {"currency"}), "CHF")

	def test_withheld_parent_currency_is_not_read_from_the_database(self):
		parent = frappe._dict(doctype="X", name="1", party_account_currency=None)
		for row in (
			frappe._dict(doctype="Line", parenttype="X", parent="1", parent_doc=parent),
			frappe._dict(doctype="Line", parenttype="X", parent="1"),
		):
			with patch.object(value_format.frappe, "db", autospec=True) as db:
				self.assertIsNone(self._format(row, set()))
			db.get_value.assert_not_called()

	def test_parent_in_memory_gives_the_currency_of_a_row(self):
		parent = frappe._dict(doctype="X", name="1", party_account_currency="EUR")
		row = frappe._dict(doctype="Line", parenttype="X", parent="1", parent_doc=parent)
		self.assertEqual(self._format(row, set()), "EUR")

	def test_fallback_fields(self):
		self.assertEqual(value_format.currency_fallback_fields(self.field), ("currency", "company"))
		self.assertEqual(value_format.currency_fallback_fields(_meta("a", "Data")), ())
