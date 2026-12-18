from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.constants import ROLE_ADMIN, ROLE_USER
from compass_ai.install import ensure_roles, ensure_settings
from compass_ai.tests.helpers import as_user, make_user

DT = "Compass Settings"


class TestSettingsPermissions(IntegrationTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		ensure_roles()
		ensure_settings()
		cls.admin = make_user("settings-a@example.com", (ROLE_ADMIN,))
		cls.plain = make_user("settings-b@example.com", (ROLE_USER,))
		cls.sysman = make_user("settings-c@example.com", ("System Manager",))

	def test_only_compass_admin_reads_and_writes(self) -> None:
		with as_user(self.admin):
			self.assertTrue(frappe.has_permission(DT, "read"))
			self.assertTrue(frappe.has_permission(DT, "write"))
		for user in (self.plain, self.sysman):
			with as_user(user):
				self.assertFalse(frappe.has_permission(DT, "read"))
				self.assertFalse(frappe.has_permission(DT, "write"))

	def test_state_field_keeps_value_and_limit_saves(self) -> None:
		with as_user(self.admin):
			doc = frappe.get_single(DT)
			old_state = doc.rag_state
			doc.rag_state = "ready"
			doc.retention_days = 33
			doc.save()
		frappe.clear_cache(doctype=DT)
		stored = frappe.get_single(DT)
		self.assertEqual(stored.rag_state, old_state)
		self.assertEqual(int(stored.retention_days), 33)
