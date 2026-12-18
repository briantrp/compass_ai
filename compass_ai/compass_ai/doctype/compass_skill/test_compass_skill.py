from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase


def new_skill(name: str, **kw) -> frappe.model.document.Document:
	return frappe.get_doc(
		{
			"doctype": "Compass Skill",
			"skill_name": name,
			"description": kw.pop("description", "d"),
			"instructions": kw.pop("instructions", "Do it."),
			**kw,
		}
	)


class TestCompassSkill(IntegrationTestCase):
	def setUp(self):
		frappe.db.rollback()

	def test_bad_names_are_refused(self):
		for name in ("Upper", "has space", "x" * 61, "dot.name", "a/b"):
			with self.assertRaises(frappe.ValidationError, msg=name):
				new_skill(name).insert()

	def test_description_becomes_one_line_and_is_limited(self):
		doc = new_skill("t-one-line", description="line one\nline two").insert()
		self.assertEqual(doc.description, "line one line two")
		with self.assertRaises(frappe.ValidationError):
			new_skill("t-long-desc", description="x" * 301).insert()

	def test_instructions_over_limit_are_refused(self):
		with self.assertRaises(frappe.ValidationError):
			new_skill("t-long", instructions="x" * 8_001).insert()
		new_skill("t-edge", instructions="x" * 8_000).insert()

	def test_origin_is_always_manual(self):
		doc = new_skill("t-origin", origin="hook").insert()
		self.assertEqual(doc.origin, "manual")
