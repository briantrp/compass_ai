from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.constants import ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.tests.factories import as_user, make_user


def make_conversation(owner: str) -> str:
	# Frappe sets owner from the session user, so create as that user.
	with as_user(owner):
		doc = frappe.new_doc("Compass Conversation")
		doc.title = "t"
		doc.insert(ignore_permissions=True)
	return doc.name


def make_message(conversation: str, owner: str, status: str = "done") -> str:
	with as_user(owner):
		doc = frappe.new_doc("Compass Message")
		doc.conversation = conversation
		doc.role = "user"
		doc.status = status
		doc.content = "hi"
		doc.insert(ignore_permissions=True)
	return doc.name


class TestCompassConversation(IntegrationTestCase):
	def setUp(self):
		ensure_roles()
		self.a = make_user("p08-a@example.com", (ROLE_USER,))
		self.b = make_user("p08-b@example.com", (ROLE_USER,))

	def test_owner_deletes_and_messages_cascade(self):
		conv = make_conversation(self.a)
		make_message(conv, self.a)
		with as_user(self.a):
			frappe.delete_doc("Compass Conversation", conv)
		self.assertFalse(frappe.db.exists("Compass Conversation", conv))
		self.assertEqual(frappe.db.count("Compass Message", {"conversation": conv}), 0)

	def test_running_message_gets_stop_key(self):
		conv = make_conversation(self.a)
		msg = make_message(conv, self.a, status="running")
		with as_user(self.a):
			frappe.delete_doc("Compass Conversation", conv)
		self.assertTrue(frappe.cache.get_value(f"compass:stop:{msg}"))

	def test_foreign_delete_raises(self):
		conv = make_conversation(self.a)
		with as_user(self.b), self.assertRaises(frappe.PermissionError):
			frappe.delete_doc("Compass Conversation", conv)
		self.assertTrue(frappe.db.exists("Compass Conversation", conv))
