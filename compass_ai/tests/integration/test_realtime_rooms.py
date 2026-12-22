"""Chat, summary and next-step events reach their user only, also when the caller has a task id.

Without an explicit room Frappe sends to the room of the task and does not wait for the commit."""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.chat.stream import StreamPublisher
from compass_ai.summary import next_steps, service
from compass_ai.summary.stream import SummaryStream

USER = "room-user@example.com"
ROOM = f"user:{USER}"


class TestRealtimeRooms(IntegrationTestCase):
	def setUp(self):
		frappe.db.rollback()
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(patch.stopall)
		patch.object(frappe.local, "task_id", "chosen-by-caller").start()
		# below publish_realtime, so that the real room choice and the wait for the commit are tested
		self.emit = patch("frappe.realtime.emit_via_redis", autospec=True).start()

	def sent(self, event: str) -> list[tuple[dict, str]]:
		return [(c.args[1], c.args[2]) for c in self.emit.call_args_list if c.args[0] == event]

	def test_chat(self):
		pub = StreamPublisher(USER, "c1", "m1")
		pub.start()
		pub.done(1, 1, "done")
		self.assertEqual([(m["type"], room) for m, room in self.sent("compass_chat")], [("start", ROOM)])
		frappe.db.commit()
		self.assertEqual(
			[(m["type"], room) for m, room in self.sent("compass_chat")], [("start", ROOM), ("done", ROOM)]
		)

	def test_chat_end_is_dropped_on_rollback(self):
		StreamPublisher(USER, "c1", "m1").error("internal")
		frappe.db.rollback()
		frappe.db.commit()
		self.assertEqual(self.sent("compass_chat"), [])

	def test_summary_and_next_steps_text(self):
		for event in ("compass_ai:summary_delta", next_steps.DELTA_EVENT):
			with self.subTest(event=event):
				stream = SummaryStream(USER, "r", "ToDo", "T1", lambda: True, event=event)
				stream.add("x")
				stream.flush()
				self.assertEqual([(m["text"], room) for m, room in self.sent(event)], [("x", ROOM)])

	def test_summary_and_next_steps_end(self):
		for event in (service.EVENT, next_steps.DONE_EVENT):
			with self.subTest(event=event):
				service.publish_result(USER, "r", "ToDo", "T1", error_kind="internal", event=event)
				self.assertEqual(self.sent(event), [])
				frappe.db.commit()
				self.assertEqual([(m["status"], room) for m, room in self.sent(event)], [("error", ROOM)])

	def test_next_steps_step(self):
		run = next_steps.NextStepsRun(None, "p", [], (), (USER, "r", "ToDo", "T1"))
		run._publish_step("get_record", "running")
		sent = self.sent(next_steps.STEP_EVENT)
		self.assertEqual([(m["tool"], room) for m, room in sent], [("get_record", ROOM)])
