from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import nowdate

from compass_ai import retention
from compass_ai.tests.integration.retention_helpers import make_conversation, make_user

A, B = "delete-a@example.com", "delete-b@example.com"


class TestUserDeletion(IntegrationTestCase):
	def setUp(self):
		for u in (A, B):
			make_user(u, ("System Manager",))
		frappe.db.delete("Compass Message")
		frappe.db.delete("Compass Conversation")
		frappe.db.delete("Compass Usage Day")
		for user in (A, B, ""):
			frappe.get_doc(
				{"doctype": "Compass Usage Day", "date": nowdate(), "user": user, "provider": "p", "tool": ""}
			).insert(ignore_permissions=True)

	def test_only_own_data_is_removed(self):
		a, b = make_conversation(A, 1), make_conversation(B, 1)
		retention.delete_user_data(frappe.get_doc("User", A))
		self.assertFalse(frappe.db.exists("Compass Conversation", a))
		self.assertFalse(frappe.db.exists("Compass Message", {"conversation": a}))
		self.assertTrue(frappe.db.exists("Compass Conversation", b))
		self.assertTrue(frappe.db.exists("Compass Message", {"conversation": b}))
		users = frappe.get_all("Compass Usage Day", pluck="user")
		self.assertCountEqual(users, [B, ""])

	def test_running_answer_gets_stop_key(self):
		conv = make_conversation(A, 1, running=True)
		running = frappe.db.get_value("Compass Message", {"conversation": conv, "status": "running"})
		retention.delete_user_data(frappe.get_doc("User", A))
		self.assertTrue(frappe.cache.get_value(f"compass:stop:{running}"))

	def test_failure_propagates(self):
		make_conversation(A, 1)
		with patch.object(retention, "_delete_conversations", side_effect=RuntimeError("boom")):
			with self.assertRaises(RuntimeError):
				retention.delete_user_data(frappe.get_doc("User", A))
