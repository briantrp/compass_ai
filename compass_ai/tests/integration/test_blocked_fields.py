"""Fields on the administrator's block list in the report, work, aggregate and link tools. The list
applies to every user, so both users must lose the field, and get it back without the block."""

from __future__ import annotations

from unittest.mock import patch

import frappe

from compass_ai.tests.helpers import allow_records
from compass_ai.tests.more_tools_case import ORDER, MoreToolsCase, run
from compass_ai.tests.perm_support import settings_override
from compass_ai.tests.tool_fixtures import ITEM, LINE, PARTY, PARTY_ONE, USER_A, USER_B
from compass_ai.tests.tool_fixtures_more import REPORT, make_builder_report
from compass_ai.tests.tool_fixtures_refs import (
	BILL,
	REF,
	REF_LINE,
	drop_ref_data,
	make_bill,
	make_ref,
	make_ref_doctypes,
)

SENTINEL = "sentinel-blocked-value"
USERS = (USER_A, USER_B)


def blocked(*pairs: tuple[str, str]):
	return settings_override(field_blocks=[{"document_type": dt, "fieldname": fn} for dt, fn in pairs])


class TestBlockedReports(MoreToolsCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_builder_report()
		frappe.db.commit()

	def script_report(self, user: str, columns: list[dict], rows: list[dict]):
		doc = frappe._dict(name="Fake Report", report_type="Script Report", is_standard="Yes")
		doc.ref_doctype = ITEM
		result = {"columns": columns, "result": rows}
		with (
			patch("compass_ai.tools.reports.get_report_doc", autospec=True, return_value=doc),
			patch("compass_ai.tools.reports.run", autospec=True, return_value=result),
		):
			return run(user, "run_report", {"report": "Fake Report"})

	def test_script_report_on_a_doctype_with_a_blocked_field_does_not_run(self):
		aliased = ([{"fieldname": "alias", "label": "Alias"}], [{"alias": SENTINEL}])
		for pair in ((ITEM, "note"), (LINE, "text")):  # own field, field of a child table
			with blocked(pair):
				for user in USERS:
					result = self.script_report(user, *aliased)
					self.assertEqual(result.error_code, "not_found_or_denied", (pair, user))
		for user in USERS:
			self.assertIn(SENTINEL, str(self.script_report(user, *aliased).data))

	def test_blocked_report_is_not_listed(self):
		doc = frappe._dict(name=REPORT, report_type="Script Report", is_standard="Yes", ref_doctype=ORDER)
		args = {"keyword": REPORT.lower()}
		with patch("compass_ai.tools.reports.get_report_doc", autospec=True, return_value=doc):
			self.assertTrue(run(USER_A, "list_reports", args).data["reports"])
			with blocked((ORDER, "note")):
				self.assertEqual(run(USER_A, "list_reports", args).data["reports"], [])

	def test_joined_column_of_a_blocked_field_is_dropped(self):
		# a Custom Report names a joined column `note-toolfix_order` when `note` is already taken
		for name in ("note", "note-toolfix_order"):
			columns = [{"fieldname": "title", "label": "Title"}, {"fieldname": name, "label": "N"}]
			rows = [{"title": "visible", name: SENTINEL}]
			with blocked((ORDER, "note")):
				for user in USERS:
					result = self.script_report(user, columns, rows)
					self.assertIn("visible", result.data["table"])
					self.assertNotIn(SENTINEL, str(result.data), (name, user))
			self.assertIn(SENTINEL, str(self.script_report(USER_A, columns, rows).data))

	def test_amount_does_not_show_a_blocked_currency(self):
		column = {"fieldname": "amount", "label": "Amount", "fieldtype": "Currency", "options": "currency"}
		rows = [{"amount": 5, "currency": "CHF"}, {"amount": 7, "currency": "EUR"}]
		chf, eur = (frappe.db.get_value("Currency", c, "symbol") or c for c in ("CHF", "EUR"))
		lines = self.script_report(USER_A, [column], rows).data["table"].splitlines()[1:]
		self.assertIn(chf, lines[0])
		self.assertIn(eur, lines[1])  # each row in its own currency
		with blocked((ORDER, "currency")):
			table = self.script_report(USER_A, [column], rows).data["table"]
		for text in (chf, eur, "CHF", "EUR"):
			self.assertNotIn(text, table)

	def test_builder_report_runs_without_the_blocked_field(self):
		with blocked((ORDER, "amount")):
			result = run(USER_A, "run_report", {"report": REPORT})
		self.assertTrue(result.ok, result)
		self.assertNotIn("Amount", result.data["table"])


class TestBlockedWork(MoreToolsCase):
	def test_reference_needs_both_fields(self):
		allow_records(self, "frappe")
		patcher = patch("compass_ai.tools.work.app_records_allowed", autospec=True, return_value=True)
		patcher.start()  # the party DocType is custom and belongs to no app
		self.addCleanup(patcher.stop)
		for user in USERS:
			todo = {"doctype": "ToDo", "allocated_to": user, "description": "Toolfix reference"}
			todo |= {"reference_type": PARTY, "reference_name": PARTY_ONE}
			frappe.get_doc(todo).insert(ignore_permissions=True)
		frappe.db.commit()
		for user in USERS:
			self.assertIn(PARTY_ONE, str(run(user, "get_my_work", {}).data["todos"]))
			for field in ("reference_name", "reference_type"):
				with blocked(("ToDo", field)):
					todos = run(user, "get_my_work", {}).data["todos"]
				self.assertTrue(todos)
				self.assertNotIn(PARTY_ONE, str(todos), (field, user))


class TestBlockedAggregate(MoreToolsCase):
	def test_amount_without_its_currency_is_refused(self):
		amount = {"doctype": ORDER, "field": "amount"}
		with blocked((ORDER, "currency")):
			for user in USERS:
				for function in ("sum", "avg", "min", "max"):
					result = run(user, "aggregate_records", {**amount, "function": function})
					self.assertFalse(result.ok, (user, function))
				for args in ({}, {"function": "sum", "field": "qty"}):
					self.assertTrue(run(user, "aggregate_records", {"doctype": ORDER, **args}).ok, args)
		self.assertTrue(run(USER_A, "aggregate_records", {**amount, "function": "sum"}).ok)


class TestBlockedLinksAndCurrency(MoreToolsCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_ref_doctypes()
		cls.dynamic = make_ref(ref_type=PARTY, ref_name=PARTY_ONE)
		cls.by_row = make_ref(lines=[{"party": PARTY_ONE}])
		cls.bill = make_bill()
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		drop_ref_data()
		super().tearDownClass()

	def linked(self, user: str, info: dict) -> set[str]:
		"""Frappe merges both kinds of link per DocType, so each test names the one it is about."""
		args = {"doctype": PARTY, "name": PARTY_ONE, "linked_doctype": REF}
		links = patch("compass_ai.tools.linked.get_linked_doctypes", autospec=True, return_value={REF: info})
		with links:
			result = run(user, "get_linked_documents", args)
		self.assertTrue(result.ok, result)
		return {r["name"] for r in result.data["linked"]}

	def test_dynamic_link_with_a_blocked_type_or_name(self):
		info = {"fieldname": ["ref_name"], "doctype_fieldname": "ref_type"}
		self.assertEqual(self.linked(USER_A, info), {self.dynamic})
		for field in ("ref_type", "ref_name"):
			with blocked((REF, field)):
				for user in USERS:
					self.assertEqual(self.linked(user, info), set(), (field, user))

	def test_link_in_a_blocked_table_or_row_field(self):
		info = {"child_doctype": REF_LINE, "fieldname": ["party"]}
		self.assertEqual(self.linked(USER_A, info), {self.by_row})
		for pair in ((REF_LINE, "party"), (REF, "lines")):
			with blocked(pair):
				for user in USERS:
					self.assertEqual(self.linked(user, info), set(), (pair, user))

	def test_row_amounts_do_not_show_the_blocked_currency_of_the_parent(self):
		symbol = frappe.db.get_value("Currency", "EUR", "symbol") or "EUR"

		def row() -> dict:
			result = run(USER_A, "get_record", {"doctype": BILL, "name": self.bill})
			return result.data["tables"]["lines"]["rows"][0]

		before = row()
		with blocked((BILL, "party_currency")):
			after = row()  # same request: a currency remembered from the first call must not return
		for field in ("rate", "factor"):
			self.assertIn(symbol, before[field], field)
			self.assertNotIn(symbol, after[field], field)
			self.assertNotIn("EUR", after[field], field)
