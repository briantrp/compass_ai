from __future__ import annotations

import frappe
from frappe.share import add as share_add
from frappe.tests import IntegrationTestCase

from compass_ai.compass_ai.doctype.compass_conversation.test_compass_conversation import (
	make_conversation,
	make_message,
)
from compass_ai.constants import ROLE_ADMIN, ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.permissions import session_query_conditions
from compass_ai.tests.factories import as_user, make_user


class TestSessionPermissions(IntegrationTestCase):
	def setUp(self):
		ensure_roles()
		self.a = make_user("p08-a@example.com", (ROLE_USER,))
		self.b = make_user("p08-b@example.com", (ROLE_USER,))
		self.admin = make_user("p08-admin@example.com", (ROLE_ADMIN, "System Manager"))
		self.conv = make_conversation(self.a)
		self.msg = make_message(self.conv, self.a)

	def test_owner_reads_and_lists(self):
		with as_user(self.a):
			self.assertTrue(frappe.has_permission("Compass Conversation", "read", doc=self.conv))
			names = frappe.get_list("Compass Conversation", pluck="name")
			self.assertIn(self.conv, names)
			self.assertIn(self.msg, frappe.get_list("Compass Message", pluck="name"))

	def test_other_user_and_admin_cannot_read(self):
		for user in (self.b, self.admin):
			with as_user(user):
				self.assertFalse(frappe.has_permission("Compass Conversation", "read", doc=self.conv))
				try:
					listed = frappe.get_list("Compass Conversation", pluck="name")
				except frappe.PermissionError:
					listed = []  # no DocPerm row at all is just as closed as an empty list
				self.assertNotIn(self.conv, listed)
				with self.assertRaises(frappe.PermissionError):
					frappe.client.get("Compass Conversation", self.conv)

	def test_share_is_blocked(self):
		with self.assertRaises(frappe.PermissionError):
			share_add(
				"Compass Conversation", self.conv, self.b, read=1, flags={"ignore_share_permission": True}
			)
		self.assertEqual(frappe.share.get_shared("Compass Conversation", self.b), [])

	def test_share_of_other_doctype_not_affected(self):
		from compass_ai.permissions import block_share

		block_share(frappe._dict(share_doctype="ToDo"))

	def test_no_create_or_write_for_compass_user(self):
		with as_user(self.a):
			self.assertFalse(frappe.has_permission("Compass Message", "create"))
			self.assertFalse(frappe.has_permission("Compass Message", "write", doc=self.msg))
			self.assertFalse(frappe.has_permission("Compass Conversation", "create"))
			with self.assertRaises(frappe.PermissionError):
				frappe.client.insert(
					{
						"doctype": "Compass Message",
						"conversation": self.conv,
						"role": "assistant",
						"content": "forged",
					}
				)

	def test_query_conditions(self):
		self.assertEqual(session_query_conditions("Administrator", "Compass Conversation"), "")
		cond = session_query_conditions(self.a, "Compass Conversation")
		self.assertIn(self.a, str(cond))
