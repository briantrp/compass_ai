from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.api import admin
from compass_ai.skills import loader
from compass_ai.tests.example_app import P
from compass_ai.tests.helpers import as_user, make_user
from compass_ai.tools import registry
from compass_ai.types import ToolSpec

RO = ToolSpec("demo_ro", "ro", {}, P + "echo", True, "hook", "demo")
RW = ToolSpec("demo_rw", "rw", {}, P + "echo", False, "hook", "demo")
SK = ToolSpec("gone", "skill", {}, "", True, "hook", "demo", "skill")


class TestToolsListing(IntegrationTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls.admin = make_user("list-admin@example.com", ("Compass Admin",))
		cls.user = make_user("list-user@example.com", ("Compass User",))
		cls.builder = make_user("list-builder@example.com", ("Compass Agent Builder",))
		frappe.db.commit()

	def setUp(self):
		frappe.db.rollback()
		self._saved = (registry.catalog, registry.overrides, loader.hook_skills)
		registry.catalog = lambda: {RO.name: RO, RW.name: RW}
		registry.overrides = lambda: {}
		loader.hook_skills = lambda: (SK,)

	def tearDown(self):
		registry.catalog, registry.overrides, loader.hook_skills = self._saved
		frappe.db.rollback()

	def items(self) -> dict[str, dict]:
		with as_user(self.admin):
			return {i["key"]: i for i in admin.list_tools_skills()["items"]}

	def test_admin_gets_tools_and_skills_with_state(self):
		items = self.items()
		self.assertFalse(items[RO.key]["enabled"])
		self.assertEqual(items[RO.key]["state"], "ok")
		self.assertEqual(items[RW.key]["state"], "unsupported")
		self.assertFalse(items[RW.key]["enabled"])
		self.assertEqual(items[SK.key]["name"], "demo/gone")
		self.assertEqual(items[SK.key]["kind"], "skill")

	def test_override_switches_and_writer_stays_off(self):
		registry.overrides = lambda: {RO.key: True, RW.key: True}
		items = self.items()
		self.assertTrue(items[RO.key]["enabled"])
		self.assertFalse(items[RW.key]["enabled"])

	def test_vanished_skill_is_absent(self):
		loader.hook_skills = lambda: ()
		self.assertNotIn(SK.key, self.items())

	def test_other_roles_are_refused(self):
		for user in (self.user, self.builder):
			with as_user(user), self.assertRaises(frappe.PermissionError):
				admin.list_tools_skills()
