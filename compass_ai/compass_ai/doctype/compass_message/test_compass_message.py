from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.compass_ai.doctype.compass_conversation.test_compass_conversation import (
	make_conversation,
)
from compass_ai.constants import MESSAGE_CONTENT_MAX_CHARS, ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.tests.factories import as_user, make_user


def new_message(conversation: str, owner: str, **values):
	doc = frappe.new_doc("Compass Message")
	doc.conversation = conversation
	doc.role = values.pop("role", "user")
	doc.content = values.pop("content", "hi")
	doc.update(values)
	return doc


def insert_as(user: str, doc) -> None:
	with as_user(user):
		doc.insert(ignore_permissions=True)


class TestCompassMessage(IntegrationTestCase):
	def setUp(self):
		ensure_roles()
		self.a = make_user("p08-a@example.com", (ROLE_USER,))
		self.b = make_user("p08-b@example.com", (ROLE_USER,))
		self.conv = make_conversation(self.a)

	def test_valid_message_inserts(self):
		doc = new_message(self.conv, self.a)
		insert_as(self.a, doc)
		self.assertEqual(doc.status, "running")

	def test_foreign_owner_raises(self):
		doc = new_message(self.conv, self.b)
		with self.assertRaises(frappe.PermissionError):
			insert_as(self.b, doc)

	def test_missing_conversation_raises(self):
		doc = new_message("does-not-exist", self.a)
		with self.assertRaises((frappe.DoesNotExistError, frappe.LinkValidationError)):
			insert_as(self.a, doc)

	def test_bad_role_raises(self):
		doc = new_message(self.conv, self.a, role="system")
		with self.assertRaises(frappe.ValidationError):
			insert_as(self.a, doc)

	def test_content_is_clamped(self):
		doc = new_message(self.conv, self.a, content="x" * (MESSAGE_CONTENT_MAX_CHARS + 50))
		insert_as(self.a, doc)
		self.assertEqual(len(doc.content), MESSAGE_CONTENT_MAX_CHARS)
