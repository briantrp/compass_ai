from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.install import ensure_roles
from compass_ai.tests.helpers import as_user, make_user


class TestCompassIndexState(IntegrationTestCase):
	def setUp(self) -> None:
		ensure_roles()
		self.admin = make_user("cis-admin@example.com", ("Compass Admin",))
		self.user = make_user("cis-user@example.com", ("Compass User",))

	def test_admin_reads_but_cannot_write_create_or_delete(self):
		with as_user(self.admin):
			self.assertTrue(frappe.has_permission("Compass Index State", "read"))
			for ptype in ("write", "create", "delete"):
				self.assertFalse(frappe.has_permission("Compass Index State", ptype), ptype)

	def test_compass_user_has_no_access(self):
		with as_user(self.user):
			self.assertFalse(frappe.has_permission("Compass Index State", "read"))

	def test_permission_rows_are_one_read_only_row(self):
		rows = frappe.get_meta("Compass Index State").permissions
		self.assertEqual([(r.role, r.read, r.write, r.create) for r in rows], [("Compass Admin", 1, 0, 0)])
