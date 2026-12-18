from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.api.guards import (
	can_read_document,
	clamp_page,
	coded,
	get_owned_conversation,
	get_owned_message,
	require_role,
	require_session,
)
from compass_ai.compass_ai.doctype.compass_conversation.test_compass_conversation import (
	make_conversation,
	make_message,
)
from compass_ai.constants import ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.tests.factories import as_user, make_user


class TestGuards(IntegrationTestCase):
	def setUp(self):
		ensure_roles()
		self.a = make_user("p08-a@example.com", (ROLE_USER,))
		self.b = make_user("p08-b@example.com", (ROLE_USER,))
		self.none = make_user("p08-none@example.com", ())

	def test_require_role(self):
		with as_user(self.none), self.assertRaises(frappe.PermissionError):
			require_role(ROLE_USER)
		with as_user(self.a):
			require_role(ROLE_USER)
		with as_user("Administrator"):
			require_role(ROLE_USER)

	def test_require_session_guest_and_token(self):
		with as_user("Guest"), self.assertRaises(frappe.PermissionError):
			require_session()
		with as_user(self.a):
			require_session()
			frappe.local.request = frappe._dict(headers={"Authorization": "token x:y"})
			try:
				with self.assertRaises(frappe.PermissionError):
					require_session()
			finally:
				frappe.local.request = None

	def test_no_oracle_between_missing_and_foreign(self):
		conv = make_conversation(self.a)
		messages = []
		with as_user(self.b):
			for name in (conv, "missing"):
				with self.assertRaises(frappe.PermissionError) as ctx:
					get_owned_conversation(name)
				messages.append(str(ctx.exception))
		self.assertEqual(messages[0], messages[1])

	def test_owned_lookup_and_for_update(self):
		conv = make_conversation(self.a)
		msg = make_message(conv, self.a)
		with as_user(self.a):
			self.assertEqual(get_owned_conversation(conv, for_update=True).name, conv)
			self.assertEqual(get_owned_message(msg).name, msg)
		with as_user("Administrator"), self.assertRaises(frappe.PermissionError):
			get_owned_conversation(conv)

	def test_clamp_page(self):
		self.assertEqual(clamp_page(-5, 0, 20, 50), (0, 20))
		self.assertEqual(clamp_page(10, 999, 20, 50), (10, 50))
		self.assertEqual(clamp_page(3, 7, 20, 50), (3, 7))

	def test_can_read_document_memo_and_no_oracle(self):
		memo: dict[tuple[str, str], bool] = {}
		self.assertTrue(can_read_document("User", self.a, self.a, memo))
		self.assertEqual(memo, {("User", self.a): True})
		self.assertFalse(can_read_document("User", "nobody@example.invalid", self.a, memo))
		self.assertFalse(can_read_document("User", None, self.a))
		self.assertFalse(can_read_document("User", self.b, self.none))

	def test_coded(self):
		self.assertEqual(coded("budget", "over"), "budget: over")
