from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.tests.helpers import as_user, make_user


class TestCompassUsageDay(IntegrationTestCase):
	def test_admin_reads_and_user_does_not(self):
		admin = make_user("usage-admin@example.com", ("Compass Admin",))
		plain = make_user("usage-user@example.com", ("Compass User",))
		with as_user(admin):
			self.assertTrue(frappe.has_permission("Compass Usage Day", "read"))
			self.assertFalse(frappe.has_permission("Compass Usage Day", "write"))
			frappe.get_list("Compass Usage Day", limit=1)
		with as_user(plain):
			self.assertFalse(frappe.has_permission("Compass Usage Day", "read"))
			with self.assertRaises(frappe.PermissionError):
				frappe.get_list("Compass Usage Day", limit=1)
