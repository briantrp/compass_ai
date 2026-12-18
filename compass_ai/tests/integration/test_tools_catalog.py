from __future__ import annotations

from unittest.mock import patch

from compass_ai.tests.helpers import allow_records
from compass_ai.tests.more_tools_case import ORDER, MoreToolsCase, run
from compass_ai.tests.tool_fixtures import ITEM, USER_A, USER_B, USER_C
from compass_ai.tools.catalog import STATUS_FIELDS


class TestListDoctypes(MoreToolsCase):
	def names(self, user: str, **args) -> set[str]:
		result = run(user, "list_doctypes", {"keyword": "toolfix", **args})
		self.assertTrue(result.ok, result)
		return {d["doctype"] for d in result.data["doctypes"]}

	def test_only_readable_parent_doctypes(self):
		self.assertTrue({ORDER, ITEM, "Toolfix Party"} <= self.names(USER_A))
		# no role, no read right: nothing, and the same answer as for an unknown keyword
		self.assertEqual(self.names(USER_C), set())

	def test_child_single_and_compass_doctypes_are_never_listed(self):
		self.assertNotIn("Toolfix Line", self.names(USER_A))
		self.assertEqual(run(USER_A, "list_doctypes", {"keyword": "Compass Settings"}).data["doctypes"], [])
		self.assertEqual(
			run("Administrator", "list_doctypes", {"keyword": "System Settings"}).data["doctypes"], []
		)

	def test_module_filter_and_limit(self):
		result = run(USER_A, "list_doctypes", {"module": "Compass AI", "limit": 1})
		self.assertEqual(len(result.data["doctypes"]), 1)
		self.assertTrue(result.data["has_more"])

	def test_app_switch_hides_doctypes_of_a_closed_app(self):
		with patch("compass_ai.app_access.records_apps", return_value=frozenset()):
			closed = run("Administrator", "list_doctypes", {"keyword": "ToDo"})
		self.assertEqual([d for d in closed.data["doctypes"] if d["doctype"] == "ToDo"], [])
		allow_records(self, "frappe")
		opened = run("Administrator", "list_doctypes", {"keyword": "ToDo"})
		self.assertIn("ToDo", {d["doctype"] for d in opened.data["doctypes"]})

	def test_empty_answer_tells_the_model_to_stop_guessing(self):
		result = run(USER_A, "list_doctypes", {"keyword": "zzz no such thing"})
		self.assertEqual(result.data["doctypes"], [])
		self.assertIn("at most one other keyword", result.data["note"])

	def test_result_stays_within_the_row_limit(self):
		result = run("Administrator", "list_doctypes", {})
		self.assertLessEqual(len(result.data["doctypes"]), 20)


class TestDescribeDoctype(MoreToolsCase):
	def describe(self, user: str, **args):
		return run(user, "describe_doctype", {"doctype": ORDER, **args})

	def test_level_one_field_only_for_level_one_user(self):
		a, b = self.describe(USER_A), self.describe(USER_B)
		self.assertIn("margin", a.data["fields"])
		self.assertNotIn("margin", b.data["fields"])
		self.assertNotIn("token", a.data["fields"])  # Password fields never leave

	def test_structure_facts(self):
		data = self.describe(USER_B).data
		self.assertEqual(data["title_field"], "title")
		self.assertEqual(data["status_field"], "status")
		self.assertIn("Draft/Open/Closed", data["fields"])
		self.assertIn("Toolfix Party", data["fields"])  # link target
		self.assertEqual(data["child_tables"], [])
		self.assertIn("status", STATUS_FIELDS)

	def test_query_narrows_the_fields(self):
		data = self.describe(USER_A, query="amo").data
		self.assertEqual(data["fields_total"], 1)

	def test_denied_for_user_without_read_and_for_blocked_doctypes(self):
		self.assertEqual(self.describe(USER_C).error_code, "not_found_or_denied")
		for doctype in ("Compass Settings", "Nope Doctype"):
			result = run(USER_A, "describe_doctype", {"doctype": doctype})
			self.assertEqual(result.error_code, "not_found_or_denied")

	def test_field_block_list_hides_a_field(self):
		with patch("compass_ai.field_access.blocks", return_value=frozenset({(ORDER, "note")})):
			self.assertNotIn("note", self.describe(USER_A).data["fields"])

	def test_big_doctype_stays_within_the_size_limit(self):
		allow_records(self, "frappe")
		result = run("Administrator", "describe_doctype", {"doctype": "User"})
		self.assertTrue(result.ok)
		self.assertFalse(result.truncated)
		self.assertLess(len(result.data["fields"]), 6_100)

	def test_closed_app_answers_like_an_unknown_doctype(self):
		with patch("compass_ai.app_access.records_apps", return_value=frozenset()):
			result = run("Administrator", "describe_doctype", {"doctype": "ToDo"})
		self.assertEqual(result.error_code, "not_found_or_denied")
