from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.api import chat
from compass_ai.exceptions import BudgetExceeded
from compass_ai.tests.integration.chat_api_helpers import (
	ADMIN,
	A,
	B,
	call,
	fake_turn,
	make_conv,
	message_of,
	setup_users,
	with_request,
)
from compass_ai.types import AIState, DailyLimit

ENQUEUE = "compass_ai.chat.service.frappe.enqueue"
OFF = AIState("off_disabled", "off_ai")
NO_PROVIDER = AIState("off_no_provider", "off_ai")


class TestApiChat(IntegrationTestCase):
	def setUp(self):
		setup_users()

	def _send(self, user=A, text="Hello", **kw):
		with patch(ENQUEUE):
			return call(user, chat.send_message, text, **kw)

	def _code(self, exc) -> str:
		return str(exc.exception).split(":")[0]

	def test_check_order_and_no_message_on_reject(self):
		before = frappe.db.count("Compass Message")
		cases = [
			({"text": "  "}, {}, "empty"),
			({"text": "x" * 8001}, {}, "too_long"),
			({"text": "hi"}, {"state": OFF}, "ai_off"),
			({"text": "hi"}, {"state": NO_PROVIDER}, "no_provider"),
		]
		for kw, extra, code in cases:
			with self.assertRaises(frappe.ValidationError) as exc, patch(ENQUEUE):
				call(A, chat.send_message, **kw, **extra)
			self.assertEqual(self._code(exc), code)
		with (
			patch("compass_ai.usage.check_budget", side_effect=BudgetExceeded),
			self.assertRaises(frappe.ValidationError) as exc,
		):
			call(A, chat.send_message, "hi")
		self.assertEqual(self._code(exc), "limit_reached")
		self.assertEqual(frappe.db.count("Compass Message"), before)

	def test_success_creates_two_messages_and_enqueues(self):
		with patch(ENQUEUE, autospec=True) as enq:
			res = call(A, chat.send_message, "Hello")
		self.assertEqual(
			set(res),
			{
				"conversation",
				"user_message",
				"assistant_message",
				"job_id",
				"provider",
				"context_status",
				"context",
			},
		)
		self.assertEqual(res["context_status"], "none")
		self.assertEqual(frappe.db.count("Compass Message", {"conversation": res["conversation"]}), 2)
		kwargs = enq.call_args.kwargs
		self.assertEqual(kwargs["queue"], "long")
		self.assertTrue(kwargs["deduplicate"])
		self.assertEqual(kwargs["job_id"], res["job_id"])

	def test_answer_running_and_context_lost(self):
		conv = make_conv(A, running=True)
		with self.assertRaises(frappe.ValidationError) as exc, patch(ENQUEUE):
			call(A, chat.send_message, "again", conversation=conv)
		self.assertEqual(self._code(exc), "answer_running")
		todo = frappe.get_doc({"doctype": "ToDo", "description": "x"}).insert(ignore_permissions=True)
		conv2 = make_conv(A, context=("ToDo", todo.name))
		with (
			patch("compass_ai.api.chat.can_read_context", return_value=False),
			self.assertRaises(frappe.ValidationError) as exc,
		):
			call(A, chat.send_message, "hi", conversation=conv2)
		self.assertEqual(self._code(exc), "context_lost")

	def test_rate_limit_31st_call(self):
		frappe.cache.delete_keys("rl:compass_ai.api.chat")
		with patch("compass_ai.api.chat.service.start_turn", return_value=fake_turn()):
			with with_request("POST"):
				for _ in range(30):
					call(A, chat.send_message, "hi")
				with self.assertRaises(frappe.RateLimitExceededError):
					call(A, chat.send_message, "hi")
				call(B, chat.send_message, "hi")  # other user untouched

	def test_stop(self):
		conv = make_conv(A, running=True)
		running, done = message_of(conv), message_of(conv, "user")
		self.assertEqual(call(A, chat.stop, running), {"status": "stopping"})
		self.assertTrue(frappe.cache.get_value(f"compass:stop:{running}"))
		self.assertEqual(call(A, chat.stop, done), {"status": "done"})
		self.assertFalse(frappe.cache.get_value(f"compass:stop:{done}"))
		with self.assertRaises(frappe.PermissionError):
			call(B, chat.stop, running)

	def test_list_only_own_masks_context_and_pages(self):
		frappe.db.delete("Compass Message")
		frappe.db.delete("Compass Conversation")
		todo = frappe.get_doc({"doctype": "ToDo", "description": "x"}).insert(ignore_permissions=True)
		mine = [make_conv(A, context=("ToDo", todo.name)) for _ in range(3)]
		make_conv(B)
		frappe.db.set_value("Compass Conversation", {"name": ("in", mine)}, "last_message_at", "2026-01-01")
		with patch("compass_ai.api.chat.can_read_context", return_value=False):
			res = call(A, chat.list_conversations, page_length=500)
		self.assertEqual(res["page_length"], 50)
		self.assertEqual(len(res["items"]), 3)
		self.assertTrue(all(i["context_name"] is None and not i["context_accessible"] for i in res["items"]))
		self.assertEqual([i["name"] for i in res["items"]], sorted(mine, reverse=True))
		page1 = call(A, chat.list_conversations, page_length=2)
		page2 = call(A, chat.list_conversations, start=2, page_length=2)
		self.assertTrue(page1["has_more"] and not page2["has_more"])
		self.assertEqual({i["name"] for i in page1["items"] + page2["items"]}, set(mine))
		self.assertEqual(call("Administrator", chat.list_conversations)["items"], [])

	def test_get_messages_parses_json_and_never_writes(self):
		conv = make_conv(A)
		todo = frappe.get_doc({"doctype": "ToDo", "description": "x"}).insert(ignore_permissions=True)
		frappe.db.set_value(
			"Compass Message",
			message_of(conv),
			{
				"tool_calls": '[{"name": "t"}]',
				"sources": f'[{{"n": 1, "doctype": "ToDo", "docname": "{todo.name}"}},'
				' {"n": 2, "doctype": "ToDo", "docname": "gone"}]',
			},
		)
		with patch("frappe.db.set_value", autospec=True) as setter:
			res = call(A, chat.get_messages, conv)
		setter.assert_not_called()
		row = next(i for i in res["items"] if i["role"] == "assistant")
		self.assertEqual(row["tool_calls"], [{"name": "t"}])
		self.assertEqual(row["sources"][1], {"n": 2, "accessible": False})
		bad = message_of(conv, "user")
		frappe.db.set_value("Compass Message", bad, "sources", "{}")
		res = call(A, chat.get_messages, conv)
		self.assertEqual(next(i for i in res["items"] if i["name"] == bad)["sources"], [])

	def test_delete_conversation(self):
		conv = make_conv(A, running=True)
		running = message_of(conv)
		with self.assertRaises(frappe.PermissionError) as foreign:
			call(B, chat.delete_conversation, conv)
		with self.assertRaises(frappe.PermissionError) as missing:
			call(B, chat.delete_conversation, "nope")
		self.assertEqual(str(foreign.exception), str(missing.exception))
		self.assertEqual(call(A, chat.delete_conversation, conv), {"deleted": True})
		self.assertTrue(frappe.cache.get_value(f"compass:stop:{running}"))
		self.assertFalse(frappe.db.exists("Compass Conversation", conv))
		self.assertFalse(frappe.db.exists("Compass Message", running))

	def test_boot_roles_provider_and_limit(self):
		frappe.db.set_single_value("Compass Settings", "enabled", 1)
		limit = DailyLimit(5, 100, "2026-12-19T00:00:00+01:00")
		with patch("compass_ai.usage.daily_limit", return_value=limit):
			user = call(A, chat.boot)
			admin = call(ADMIN, chat.boot)
		self.assertTrue(user["access"]["user"])
		self.assertEqual(user["limit"]["resets_at"], limit.resets_at)
		self.assertTrue(admin["access"]["admin"] and not admin["access"]["user"])
		self.assertIsNone(admin["limit"])
		self.assertFalse(admin["can_chat"])
		with self.assertRaises(frappe.PermissionError):
			call("p19-norole@example.com", chat.boot)
