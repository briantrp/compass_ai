from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.tests.helpers import as_user, make_user


class TestSkillsPermissions(IntegrationTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls.a = make_user("skill-a@example.com", ("Compass Agent Builder",))
		cls.b = make_user("skill-b@example.com", ("Compass Agent Builder",))
		cls.plain = make_user("skill-plain@example.com", ("Compass User",))
		cls.admin = make_user("skill-admin@example.com", ("Compass Admin",))
		frappe.db.commit()  # users must survive the rollback in setUp

	def setUp(self):
		frappe.db.rollback()
		if frappe.db.exists("Compass Skill", "perm-skill"):
			frappe.delete_doc("Compass Skill", "perm-skill", force=True)
		with as_user(self.a):
			frappe.get_doc(
				{
					"doctype": "Compass Skill",
					"skill_name": "perm-skill",
					"description": "d",
					"instructions": "text",
				}
			).insert()

	def tearDown(self):
		frappe.db.rollback()

	def test_builder_b_cannot_see_or_touch_builder_a_skill(self):
		with as_user(self.b):
			self.assertEqual(frappe.get_list("Compass Skill", filters={"name": "perm-skill"}), [])
			with self.assertRaises(frappe.PermissionError):
				frappe.get_doc("Compass Skill", "perm-skill").check_permission("read")
			with self.assertRaises(frappe.PermissionError):
				frappe.get_doc("Compass Skill", "perm-skill").check_permission("write")

	def test_owner_reads_and_writes(self):
		with as_user(self.a):
			self.assertEqual(len(frappe.get_list("Compass Skill", filters={"name": "perm-skill"})), 1)
			self.assertTrue(frappe.has_permission("Compass Skill", "write", "perm-skill"))

	def test_user_without_builder_role_has_nothing(self):
		with as_user(self.plain):
			self.assertFalse(frappe.has_permission("Compass Skill", "read"))
			self.assertFalse(frappe.has_permission("Compass Skill", "create"))
			with self.assertRaises(frappe.PermissionError):
				frappe.get_list("Compass Skill")

	def test_admin_can_do_everything(self):
		with as_user(self.admin):
			self.assertEqual(len(frappe.get_list("Compass Skill", filters={"name": "perm-skill"})), 1)
			for ptype in ("read", "write", "create", "delete"):
				self.assertTrue(frappe.has_permission("Compass Skill", ptype), ptype)

	def test_builder_cannot_write_settings(self):
		with as_user(self.a):
			self.assertFalse(frappe.has_permission("Compass Settings", "write"))
