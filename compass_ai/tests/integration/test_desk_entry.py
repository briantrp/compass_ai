from __future__ import annotations

from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import boot, hooks
from compass_ai.constants import ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.tests.helpers import as_user, make_user

WORKSPACE = Path(__file__).resolve().parents[2] / "compass_ai" / "workspace" / "compass" / "compass.json"


class TestDeskEntry(IntegrationTestCase):
	def setUp(self):
		ensure_roles()
		self.with_role = make_user("p27-a@example.com", (ROLE_USER,))
		self.without = make_user("p27-b@example.com", ("System Manager",))

	def test_can_see_app_two_users(self):
		with as_user(self.with_role):
			self.assertTrue(boot.can_see_app())
		with as_user(self.without):
			self.assertFalse(boot.can_see_app())

	def test_no_desk_workspace_shipped(self):
		self.assertFalse(WORKSPACE.parent.exists())

	def test_hooks_carry_bundles_and_apps_entry(self):
		self.assertIn("compass_forms.bundle.js", hooks.app_include_js)
		self.assertIn("compass_launcher.bundle.js", hooks.app_include_js)
		entry = hooks.add_to_apps_screen[0]
		self.assertEqual(entry["route"], "/compass/chat")
		self.assertTrue(callable(frappe.get_attr(entry["has_permission"])))
