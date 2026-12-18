"""Reasoning is stored per assistant answer, shown by get_messages and never sent back to the model."""

from __future__ import annotations

import frappe

from compass_ai.api import chat
from compass_ai.chat import loop, service
from compass_ai.constants import REASONING_MAX_CHARS
from compass_ai.tests.helpers import as_user
from compass_ai.tests.integration.chat_api_helpers import call, make_conv, message_of
from compass_ai.tests.integration.test_chat_loop import U1, U2, LoopCase
from compass_ai.tests.llm_mock import text_turn, tool_turn
from compass_ai.types import StreamEvent


def thought(text: str) -> StreamEvent:
	return StreamEvent("reasoning", text=text)


class TestChatReasoning(LoopCase):
	def test_stored_and_delivered(self):
		self.llm.turns = [[thought("Let me "), thought("think."), *text_turn("Answer.")]]
		msg = self.run_it()
		self.assertEqual(msg.reasoning, "Let me think.")
		rows = call(U1, chat.get_messages, self.start.conversation)["items"]
		by_role = {r["role"]: r for r in rows}
		self.assertEqual(by_role["assistant"]["reasoning"], "Let me think.")
		self.assertEqual(by_role["user"]["reasoning"], "")

	def test_steps_are_joined_and_answer_without_thinking_is_empty(self):
		self.llm.turns = [
			[thought("First."), *tool_turn("get_record", {"name": "T1"})],
			[thought("Second."), *text_turn("Done.")],
		]
		self.assertEqual(self.run_it().reasoning, "First.\n\nSecond.")

	def test_no_reasoning_gives_empty_string(self):
		self.llm.turns = [text_turn("Plain.")]
		self.assertEqual(self.run_it().reasoning, "")
		rows = call(U1, chat.get_messages, self.start.conversation)["items"]
		self.assertEqual([r["reasoning"] for r in rows], ["", ""])

	def test_capped(self):
		self.llm.turns = [[thought("x" * (REASONING_MAX_CHARS + 500)), thought("more"), *text_turn("A.")]]
		self.assertEqual(len(self.run_it().reasoning), REASONING_MAX_CHARS)

	def test_not_sent_back_to_the_model(self):
		self.llm.turns = [[thought("SECRET-THOUGHT"), *text_turn("First answer.")]]
		self.run_it()
		# second question in the same conversation: the history must not carry the thinking
		with as_user(U1):
			second = service.start_turn(
				U1, "Next?", conversation=self.start.conversation, context_doctype=None, context_name=None
			)
		frappe.db.commit()
		self.llm.turns = [text_turn("Second answer.")]
		with as_user(U1):
			loop.run_turn(second.assistant_message)
		sent = [m for call_ in self.llm.calls for m in call_[0]]
		blob = " ".join(str(getattr(m, "content", "")) for m in sent)
		self.assertIn("First answer.", blob)
		self.assertNotIn("SECRET-THOUGHT", blob)
		history = service.load_history(
			self.start.conversation, frappe.get_doc("Compass Message", second.assistant_message)
		)
		self.assertTrue(all(not hasattr(m, "reasoning") for m in history))

	def test_other_user_cannot_read_it(self):
		self.llm.turns = [[thought("private"), *text_turn("A.")]]
		self.run_it()
		with self.assertRaises(frappe.PermissionError):
			call(U2, chat.get_messages, self.start.conversation)
		with as_user(U2):  # a direct read hits the same owner rule
			rows = frappe.get_list(
				"Compass Message", filters={"conversation": self.start.conversation}, fields=["reasoning"]
			)
		self.assertEqual(rows, [])

	def test_deleted_with_conversation(self):
		conv = make_conv(U1)
		frappe.db.set_value("Compass Message", message_of(conv), "reasoning", "gone soon")
		call(U1, chat.delete_conversation, conv)
		self.assertFalse(frappe.db.exists("Compass Message", {"conversation": conv}))


class TestEmptyAnswer(LoopCase):
	def test_empty_then_text_retries_once(self):
		self.llm.turns = [[thought("thinking"), *text_turn("  \n")], text_turn("Real answer.")]
		msg = self.run_it()
		self.assertEqual((msg.status, msg.content), ("done", "Real answer."))
		self.assertEqual(msg.reasoning, "thinking")  # kept across the retry
		self.assertEqual(len(self.llm.calls), 2)

	def test_empty_twice_is_an_error_never_done(self):
		self.llm.turns = [text_turn(""), [thought("still thinking"), *text_turn("")]]
		msg = self.run_it()
		self.assertEqual((msg.status, msg.error_kind), ("error", "empty_answer"))
		self.assertEqual(msg.reasoning, "still thinking")
		self.assertEqual(self.types()[-1], "error")
		self.assertEqual(self.events[-1]["message"]["error_kind"], "empty_answer")

	def test_empty_after_tool_results(self):
		self.llm.turns = [tool_turn("get_record", {"name": "T1"}), text_turn(""), text_turn("Now text.")]
		msg = self.run_it()
		self.assertEqual((msg.status, msg.content), ("done", "Now text."))
