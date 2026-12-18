from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.chat.stream import StreamPublisher
from compass_ai.types import SourceRef, StreamEvent, ToolCall, ToolResult


class Clock:
	def __init__(self) -> None:
		self.t = 0.0

	def __call__(self) -> float:
		return self.t


def make():
	sent: list[dict] = []
	clock = Clock()

	def send(**kw):
		sent.append(kw)

	return StreamPublisher("a@x.com", "c1", "m1", clock=clock, send=send), sent, clock


def types(sent):
	return [s["message"]["type"] for s in sent]


class TestStreamPublisher(UnitTestCase):
	def test_deltas_are_bundled_and_seq_is_gapless(self):
		pub, sent, clock = make()
		pub.start()
		pub.add(StreamEvent("text", text="a"))
		self.assertFalse(pub.due())
		pub.add(StreamEvent("text", text="b"))
		pub.add(StreamEvent("reasoning", text="r"))
		clock.t = 0.06
		self.assertTrue(pub.due())
		pub.flush()
		pub.flush()  # nothing pending: nothing sent
		pub.done(1, 2, "done", ())
		self.assertEqual(types(sent), ["start", "delta", "reasoning", "done"])
		self.assertEqual(sent[1]["message"]["text"], "ab")
		self.assertEqual([s["message"]["seq"] for s in sent], [0, 1, 2, 3])

	def test_user_after_commit_and_single_end(self):
		pub, sent, _ = make()
		pub.start()
		pub.notice("context_cut")
		pub.done(1, 1, "done", (SourceRef("ToDo", "T1", "x", 1),))
		self.assertEqual(types(sent), ["start", "notice", "sources", "done"])
		self.assertTrue(all(s["user"] == "a@x.com" for s in sent))
		self.assertEqual([s["after_commit"] for s in sent], [False, False, False, True])
		with self.assertRaises(RuntimeError):
			pub.stopped()
		with self.assertRaises(RuntimeError):
			pub.done(0, 0, "done", ())

	def test_tool_events_carry_no_result_content(self):
		pub, sent, _ = make()
		call = ToolCall("c1", "get_record", '{"name": "T1", "api_key": "hunter2"}')
		pub.tool_start(call)
		pub.tool_end(call, ToolResult(False, "text", "tool_failed"), 5)
		start, end = (s["message"] for s in sent)
		self.assertEqual(start["summary"], "name=T1, api_key=***")
		self.assertEqual(end["status"], "error")
		self.assertEqual(end["error_code"], "tool_failed")
		self.assertNotIn("text", end)

	def test_error_event(self):
		pub, sent, _ = make()
		pub.error("internal", "abcd1234")
		self.assertEqual(sent[0]["message"]["error_id"], "abcd1234")
		self.assertTrue(sent[0]["after_commit"])
