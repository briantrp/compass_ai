from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import nowdate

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
		self.assertEqual(result["providers"][0]["provider"], "prov")
		self.assertEqual(result["tools"], [{"date": nowdate(), "tool": "search", "errors": 1}])
		self.assertNotIn(self.user, str(result))
		self.assertIsInstance(result["usage"][0]["cost"], float)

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
