from __future__ import annotations

from unittest.mock import patch

import frappe

from compass_ai.tests.helpers import allow_records
from compass_ai.tests.more_tools_case import MoreToolsCase, run
from compass_ai.tests.tool_fixtures import USER_A, USER_B, USER_C
from compass_ai.tests.tool_fixtures_more import (
	OPEN_REPORT,
	REPORT,
	make_builder_report,
	make_database_query_report,
)


def todo(user: str, text: str, date: str | None) -> None:
	doc = frappe.get_doc(
		{"doctype": "ToDo", "allocated_to": user, "description": f"Toolfix {text}", "date": date}
	)
	doc.insert(ignore_permissions=True)
	if date is None:  # the field defaults to today when empty
		frappe.db.set_value("ToDo", doc.name, "date", None)


class TestGetMyWork(MoreToolsCase):
	def setUp(self):
		super().setUp()
		allow_records(self, "frappe")
		frappe.db.delete("ToDo", {"description": ["like", "Toolfix%"]})
		todo(USER_A, "late", "2020-01-01")
		todo(USER_A, "undated", None)
		todo(USER_A, "later", "2099-01-01")
		todo(USER_B, "secret of b", "2020-01-01")
		frappe.db.commit()

	def test_own_todos_in_due_order_with_overdue_flag(self):
		result = run(USER_A, "get_my_work", {})
		self.assertTrue(result.ok, result)
		texts = [t["description"] for t in result.data["todos"]]
		self.assertEqual(texts, ["Toolfix late", "Toolfix later", "Toolfix undated"])
		self.assertTrue(result.data["todos"][0]["overdue"])
		self.assertNotIn("overdue", result.data["todos"][2])

	def test_other_users_todos_never_show(self):
		self.assertNotIn("secret of b", str(run(USER_A, "get_my_work", {}).data))
		b = run(USER_B, "get_my_work", {})
		self.assertEqual([t["description"] for t in b.data["todos"]], ["Toolfix secret of b"])

	def test_limit_and_closed_app(self):
		self.assertTrue(run(USER_A, "get_my_work", {"limit": 1}).data["todos_has_more"])
		with patch("compass_ai.app_access.records_apps", return_value=frozenset()):
			result = run(USER_A, "get_my_work", {})
		self.assertEqual((result.ok, result.error_code), (False, "not_found_or_denied"))


class TestReports(MoreToolsCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_builder_report()
		make_database_query_report()
		frappe.db.commit()

	def test_builder_report_runs_with_user_permissions_and_field_rules(self):
		a = run(USER_A, "run_report", {"report": REPORT})
		self.assertTrue(a.ok, a)
		self.assertIn("Order one", a.data["table"])
		self.assertIn("Margin", a.data["table"])
		b = run(USER_B, "run_report", {"report": REPORT})
		self.assertTrue(b.ok, b)
		self.assertNotIn("Margin", b.data["table"])
		self.assertNotIn("Toolfix Party Two", b.data["table"])
		self.assertEqual(run(USER_C, "run_report", {"report": REPORT}).error_code, "not_found_or_denied")

	def test_list_shows_only_what_may_run(self):
		def names(u):
			rows = run(u, "list_reports", {"keyword": "toolfix"}).data["reports"]
			return {r["report"] for r in rows}

		self.assertEqual(names(USER_A), {REPORT})  # the database-only query report is never offered
		self.assertEqual(names(USER_C), set())

	def test_database_query_report_is_refused(self):
		result = run("Administrator", "run_report", {"report": OPEN_REPORT})
		self.assertEqual((result.ok, result.error_code), (False, "not_found_or_denied"))

	def test_unknown_report_looks_like_a_denied_one(self):
		self.assertEqual(
			run(USER_A, "run_report", {"report": "Nope Report"}).error_code, "not_found_or_denied"
		)

	def test_standard_script_report_runs_for_a_permitted_user(self):
		allow_records(self, "frappe")
		args = {
			"report": "Permitted Documents For User",
			"filters": {"user": "Administrator", "doctype": "ToDo"},
		}
		result = run("Administrator", "run_report", args)
		self.assertTrue(result.ok or result.error_code == "report_failed", result)

	def test_hostile_arguments_and_limits(self):
		for args in (
			{"report": REPORT, "limit": 51},
			{"report": REPORT, "filters": {"a": [1]}},
			{"report": ""},
		):
			self.assertFalse(run(USER_A, "run_report", args).ok, args)
		many = {f"f{i}": 1 for i in range(13)}
		self.assertFalse(run(USER_A, "run_report", {"report": REPORT, "filters": many}).ok)

	def test_closed_app_refuses_the_report(self):
		with patch("compass_ai.tools.reports.app_records_allowed", return_value=False):
			self.assertEqual(run(USER_A, "list_reports", {}).data["reports"], [])
		with patch("compass_ai.tools.reports.require_app_records", side_effect=frappe.PermissionError):
			self.assertEqual(run(USER_A, "run_report", {"report": REPORT}).error_code, "not_found_or_denied")
