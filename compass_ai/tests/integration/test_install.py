from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.constants import ROLES
from compass_ai.install import after_migrate, ensure_roles
from compass_ai.tests.helpers import make_user


def _count_roles() -> int:
	return frappe.db.count("Role", {"name": ("in", ROLES)})


class TestInstall(IntegrationTestCase):
	def test_ensure_roles_creates_three_roles_with_desk_access(self):
		ensure_roles()
		for role in ROLES:
			self.assertEqual(frappe.db.get_value("Role", role, "desk_access"), 1)

	def test_ensure_roles_twice_creates_no_duplicates_and_assigns_nothing(self):
		ensure_roles()
		assigned = frappe.db.count("Has Role", {"role": ("in", ROLES)})
		ensure_roles()
		self.assertEqual(_count_roles(), 3)
		self.assertEqual(frappe.db.count("Has Role", {"role": ("in", ROLES)}), assigned)

	def test_after_migrate_twice_keeps_roles_unchanged(self):
		after_migrate()
		before = _count_roles()
		after_migrate()
		self.assertEqual(_count_roles(), before)

	def test_roles_user_with_role_has_it_and_user_without_does_not(self):
		ensure_roles()
		a = make_user("compass-a@example.com", ("Compass User",))
		b = make_user("compass-b@example.com")
		c = make_user("compass-c@example.com", ("System Manager",))
		self.assertIn("Compass User", frappe.get_roles(a))
		self.assertNotIn("Compass User", frappe.get_roles(b))
		self.assertFalse(set(ROLES) & set(frappe.get_roles(c)))
