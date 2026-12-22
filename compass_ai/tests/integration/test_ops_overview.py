from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime, nowdate

from compass_ai import usage
from compass_ai.api import admin
from compass_ai.constants import ROLE_ADMIN, ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.tests.helpers import as_user, make_user


class TestOpsOverview(IntegrationTestCase):
	def setUp(self):
		ensure_roles()
		self.admin = make_user("p15-admin@example.com", (ROLE_ADMIN,))
		self.user = make_user("p15-user@example.com", (ROLE_USER,))
		frappe.db.delete("Compass Usage Day")
		frappe.db.delete("Compass Index State")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.delete("Compass Usage Day")
		frappe.db.delete("Compass Index State")

	def test_roles(self):
		with as_user(self.admin):
			self.assertIn("usage", admin.ops_overview())
		for user in (self.user, "Guest"):
			with as_user(user), self.assertRaises(frappe.PermissionError):
				admin.ops_overview()

	def test_content_sum_rows_and_tool_errors(self):
		usage.record(self.user, "prov", 100, 50)
		usage.count_error("prov")
		usage.count_tool_error("search")
		with as_user(self.admin):
			result = admin.ops_overview()
		self.assertEqual(result["usage"][0]["tokens_in"], 100)  # user row not double counted
		self.assertEqual(result["usage"][0]["errors"], 1)
		gone = {"provider": "prov", "kind": "", "last_test_ok": None, "errors_today": 1, "errors_period": 1}
		self.assertIn(gone, result["providers"])
		self.assertEqual(result["tools"], [{"tool": "search", "errors_today": 1, "errors_period": 1}])
		self.assertNotIn(self.user, str(result))
		self.assertIsInstance(result["usage"][0]["cost"], float)

	def test_provider_test_state_and_errors_by_day(self):
		doc = frappe.get_doc(
			{
				"doctype": "Compass Provider",
				"provider_name": "p15-ops",
				"kind": "chat",
				"base_url": "https://api.example.com/v1",
				"model": "m",
			}
		).insert(ignore_permissions=True)
		self.addCleanup(frappe.delete_doc, "Compass Provider", doc.name, force=True)
		usage.count_error(doc.name)
		usage.count_error(doc.name)
		frappe.db.set_value(
			"Compass Usage Day",
			{"provider": doc.name},
			"date",
			add_days(nowdate(), -1),
			update_modified=False,
		)

		def row(days: int) -> dict:
			with as_user(self.admin):
				rows = admin.ops_overview(days=days)["providers"]
			return next(r for r in rows if r["provider"] == doc.name)

		self.assertEqual((row(7)["errors_today"], row(7)["errors_period"]), (0, 2))
		self.assertEqual(row(1)["errors_period"], 0)
		self.assertIsNone(row(7)["last_test_ok"])
		doc.db_set({"last_test_ok": 0, "last_test_at": now_datetime()}, update_modified=False)
		self.assertIs(row(7)["last_test_ok"], False)
		doc.db_set({"last_test_ok": 1}, update_modified=False)
		self.assertIs(row(7)["last_test_ok"], True)

	def test_index_paging(self):
		for i in range(3):
			frappe.get_doc(
				{"doctype": "Compass Index State", "app": "app", "document_type": f"DT{i}", "pending": i}
			).insert(ignore_permissions=True)
		with as_user(self.admin):
			first = admin.ops_overview(page_length=2)
			second = admin.ops_overview(start=2, page_length=2)
		self.assertEqual(len(first["index"]), 2)
		self.assertTrue(first["index_has_more"])
		self.assertEqual([r["doctype"] for r in second["index"]], ["DT2"])
		self.assertFalse(second["index_has_more"])
