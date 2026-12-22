from __future__ import annotations

import json

from frappe.tests import UnitTestCase

from compass_ai.chat.accumulator import Accumulator
from compass_ai.chat.stream import summarize_arguments
from compass_ai.types import StreamEvent


class TestAccumulator(UnitTestCase):
	def test_calls_over_chunks_sorted_by_index(self):
		acc = Accumulator()
		acc.add(StreamEvent("tool_call", text='{"a"', call_index=1, call_id="x", call_name="t2"))
		acc.add(StreamEvent("tool_call", text='{"q":', call_index=0, call_id="y", call_name="t1"))
		acc.add(StreamEvent("tool_call", text=" 1}", call_index=0))
		acc.add(StreamEvent("tool_call", text=": 2}", call_index=1))
		self.assertEqual([c.name for c in acc.calls], ["t1", "t2"])
		self.assertEqual(acc.calls[0].arguments, '{"q": 1}')

	def test_missing_id_and_nameless_entry(self):
		acc = Accumulator()
		acc.add(StreamEvent("tool_call", text="{}", call_index=2, call_name="t"))
		acc.add(StreamEvent("tool_call", text="{}", call_index=3))
		self.assertEqual([c.id for c in acc.calls], ["call_2"])

	def test_usage_finish_and_message(self):
		acc = Accumulator()
		acc.add(StreamEvent("text", text="Hi"))
		acc.add(StreamEvent("usage", tokens_in=3, tokens_out=4))
		acc.add(StreamEvent("finish", finish_reason="stop"))
		msg = acc.as_assistant_message()
		self.assertEqual((acc.tokens_in, acc.tokens_out, acc.finish_reason), (3, 4, "stop"))
		self.assertEqual((msg.role, msg.content, msg.tool_calls), ("assistant", "Hi", ()))


class TestSummarize(UnitTestCase):
	def test_truncates_and_masks(self):
		out = summarize_arguments('{"q": "' + "x" * 100 + '", "password": "p", "My_Token": "t"}')
		self.assertIn("q=" + "x" * 40 + ",", out)
		self.assertIn("password=***", out)
		self.assertIn("My_Token=***", out)
		self.assertLessEqual(len(summarize_arguments('{"a": "' + "y" * 500 + '"}' * 1)), 160)

	def test_a_name_that_only_contains_a_secret_word_is_shown(self):
		out = summarize_arguments('{"keyword": "invoice", "monkey": "a"}')
		self.assertEqual(out, "keyword=invoice, monkey=a")

	def test_secret_names_in_any_spelling_are_masked(self):
		names = (
			"api_key",
			"apiKey",
			"apikey",
			"API_KEY",
			"access_token",
			"client-secret",
			"passwords",
			"key",
		)
		for name in names:
			self.assertEqual(summarize_arguments(json.dumps({name: "v"})), f"{name}=***")

	def test_invalid_gives_empty(self):
		self.assertEqual(summarize_arguments("nope"), "")
		self.assertEqual(summarize_arguments("[1]"), "")
