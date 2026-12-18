from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.api import chat
from compass_ai.tests.integration.chat_api_helpers import (
	NOROLE,
	A,
	B,
	call,
	make_conv,
	message_of,
	setup_users,
	with_request,
)


class TestApiChatPermissions(IntegrationTestCase):
	def setUp(self):
		setup_users()
		self.conv = make_conv(A)
		self.msg = message_of(self.conv)

	def _calls(self):
		return {
			"send_message": lambda: chat.send_message("hi"),
			"stop": lambda: chat.stop(self.msg),
			"list_conversations": chat.list_conversations,
			"get_messages": lambda: chat.get_messages(self.conv),
			"delete_conversation": lambda: chat.delete_conversation(self.conv),
			"boot": chat.boot,
		}

	def test_no_role_refused_on_all_six(self):
		for name, fn in self._calls().items():
			with (
				self.subTest(name),
				self.assertRaises(frappe.PermissionError),
				patch("compass_ai.chat.service.frappe.enqueue"),
			):
				call(NOROLE, fn)

	def test_authorization_header_refused(self):
		for name, fn in self._calls().items():
			with (
				self.subTest(name),
				with_request("GET", "token a:b"),
				self.assertRaises(frappe.PermissionError),
			):
				call(A, fn)

	def test_foreign_and_missing_look_the_same(self):
		pairs = (
			(lambda c, m: chat.get_messages(c), self.conv, "nope"),
			(lambda c, m: chat.stop(m), self.msg, "nope"),
			(lambda c, m: chat.delete_conversation(c), self.conv, "nope"),
		)
		for fn, real, fake in pairs:
			with self.assertRaises(frappe.PermissionError) as foreign:
				call(B, fn, real, real)
			with self.assertRaises(frappe.PermissionError) as missing:
				call(B, fn, fake, fake)
			self.assertEqual(str(foreign.exception), str(missing.exception))

	def test_source_and_context_without_read_right(self):
		todo = frappe.get_doc({"doctype": "ToDo", "description": "x"}).insert(ignore_permissions=True)
		conv = make_conv(A, context=("ToDo", todo.name))
		frappe.db.set_value(
			"Compass Message",
			message_of(conv),
			"sources",
			f'[{{"n": 1, "doctype": "ToDo", "docname": "{todo.name}"}}]',
		)
		with (
			patch("compass_ai.rag.retriever._may_read", return_value=False),
			patch("compass_ai.api.chat.can_read_context", return_value=False),
		):
			msgs = call(A, chat.get_messages, conv)
			convs = call(A, chat.list_conversations)
		row = next(i for i in msgs["items"] if i["role"] == "assistant")
		self.assertEqual(row["sources"], [{"n": 1, "accessible": False}])
		item = next(i for i in convs["items"] if i["name"] == conv)
		self.assertIsNone(item["context_name"])
		self.assertFalse(item["context_accessible"])
