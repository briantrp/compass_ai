from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from compass_ai.chat import service
from compass_ai.constants import ROLE_USER, STALE_MESSAGE_S
from compass_ai.tests.helpers import as_user, make_user

U1 = "chat-svc-a@example.com"


def _start(text="Hello", conversation=None):
	return service.start_turn(U1, text, conversation=conversation, context_doctype=None, context_name=None)


class TestChatService(IntegrationTestCase):
	def setUp(self):
		frappe.db.rollback()
		make_user(U1, (ROLE_USER,))
		self._enqueue = patch("frappe.enqueue", autospec=True).start()
		self.addCleanup(patch.stopall)

	def tearDown(self):
		frappe.db.rollback()
		frappe.db.delete("Compass Message", {"owner": U1})
		frappe.db.delete("Compass Conversation", {"owner": U1})

	def test_start_turn_creates_rows_and_enqueues(self):
		with as_user(U1):
			start = _start("x" * 100)
		conv = frappe.get_doc("Compass Conversation", start.conversation)
		self.assertEqual(len(conv.title), 60)
		user_msg = frappe.get_doc("Compass Message", start.user_message)
		answer = frappe.get_doc("Compass Message", start.assistant_message)
		self.assertEqual((user_msg.role, user_msg.status), ("user", "done"))
		self.assertEqual((answer.role, answer.status, answer.owner), ("assistant", "running", U1))
		kw = self._enqueue.call_args.kwargs
		self.assertEqual(kw["queue"], "long")
		self.assertTrue(kw["enqueue_after_commit"])
		self.assertEqual(kw["message"], start.assistant_message)

	def test_second_answer_in_same_conversation_is_refused(self):
		with as_user(U1):
			start = _start()
			with self.assertRaises(frappe.ValidationError) as cm:
				_start("again", conversation=start.conversation)
		self.assertIn("answer_running", str(cm.exception))

	def test_third_concurrent_turn_of_a_user_is_refused(self):
		with as_user(U1):
			_start("one")
			_start("two")
			with self.assertRaises(frappe.ValidationError) as cm:
				_start("three")
		self.assertIn("answer_running", str(cm.exception))

	def test_stale_running_message_does_not_count_and_is_marked(self):
		with as_user(U1):
			old = _start("old")
		old_time = add_to_date(now_datetime(), seconds=-STALE_MESSAGE_S - 60)
		frappe.db.set_value("Compass Message", old.assistant_message, "creation", old_time)
		with as_user(U1):
			fresh = _start("fresh", conversation=old.conversation)  # stale one does not block
		service.mark_stale_messages()
		stale = frappe.db.get_value(
			"Compass Message", old.assistant_message, ["status", "error_kind"], as_dict=True
		)
		self.assertEqual((stale.status, stale.error_kind), ("error", "interrupted"))
		self.assertEqual(frappe.db.get_value("Compass Message", fresh.assistant_message, "status"), "running")

	def test_load_history_returns_done_rows_before_the_answer(self):
		with as_user(U1):
			first = _start("q1")
			frappe.db.set_value(
				"Compass Message", first.assistant_message, {"status": "done", "content": "a1"}
			)
			second = _start("q2", conversation=first.conversation)
			answer = frappe.get_doc("Compass Message", second.assistant_message)
			rows = service.load_history(first.conversation, answer)
		self.assertEqual(
			[(m.role, m.content) for m in rows], [("user", "q1"), ("assistant", "a1"), ("user", "q2")]
		)
