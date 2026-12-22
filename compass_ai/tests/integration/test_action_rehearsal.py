"""A draft that would not save is not proposed; checking it writes nothing."""

from __future__ import annotations

from unittest.mock import patch

import frappe

from compass_ai.actions import rehearsal
from compass_ai.tests.action_case import ActionCase
from compass_ai.tests.factories import _ensure_doctype

STRICT = "Actiontest Strict"


class TestDraftRehearsal(ActionCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_ensure_doctype(
			STRICT,
			[
				{"fieldname": "title", "fieldtype": "Data", "label": "Title"},
				{"fieldname": "account", "fieldtype": "Data", "label": "Account", "reqd": 1},
			],
			permissions=[{"role": cls.base, "read": 1, "write": 1, "create": 1}],
		)
		frappe.db.commit()

	def draft(self, **values):
		return self.call("create_draft", {"doctype": STRICT, "values": values})

	def test_missing_required_field_is_named_and_nothing_is_stored(self):
		before = frappe.db.count("Compass Action")
		result = self.draft(title="N")
		self.assertEqual(result.error_code, "would_not_save")
		self.assertIn("account", result.data)
		self.assertEqual((frappe.db.count(STRICT), frappe.db.count("Compass Action")), (0, before))

	def test_complete_draft_is_proposed_without_creating_the_document(self):
		result = self.draft(title="N", account="Bank")
		self.assertTrue(result.ok, result.data)
		self.assertEqual(frappe.db.count(STRICT), 0)

	def test_refusal_of_the_controller_does_not_leak_its_message(self):
		def refuse(doc):
			frappe.db.set_value("User", "Administrator", "bio", "rehearsal-side-effect")
			frappe.throw("secret amount 4711")

		with patch.object(rehearsal, "_save_checks", side_effect=refuse, autospec=True):
			result = self.draft(title="N", account="Bank")
		self.assertEqual(result.error_code, "would_not_save")
		self.assertNotIn("4711", result.data)
		self.assertNotEqual(frappe.db.get_value("User", "Administrator", "bio"), "rehearsal-side-effect")
		self.assertEqual(frappe.get_message_log(), [])
