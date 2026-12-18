"""Summary delta events: order, sum equals the end text, access, retry reset, no reasoning."""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.constants import ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.summary import service, stream
from compass_ai.tests.helpers import allow_records, as_user, make_user
from compass_ai.tests.llm_mock import FakeLLM
from compass_ai.types import AIState, ProviderConfig, StreamEvent

CONNECT = "compass_ai.summary.service.connect"
PUBLISH = "compass_ai.summary.service.frappe.publish_realtime"
CONFIG = ProviderConfig("prov", "https://x.example.com/v1", "m", "chat", api_key="k")
ACTIVE = AIState("active", "off_ai")
DELTA, DONE = "compass_ai:summary_delta", "compass_ai:summary_done"


class Clock:
	"""Each call advances by `step` seconds so every part is due for a flush."""

	def __init__(self, step: float) -> None:
		self.t, self.step = 0.0, step

	def __call__(self) -> float:
		self.t += self.step
		return self.t


def _turn(*parts: str, reasoning: tuple[str, ...] = ()) -> list[StreamEvent]:
	events = [StreamEvent("reasoning", text=r) for r in reasoning]
	events += [StreamEvent("text", text=p) for p in parts]
	return events + [StreamEvent("usage", tokens_in=5, tokens_out=3)]


class TestSummaryStream(IntegrationTestCase):
	def setUp(self):
		allow_records(self, "frappe")
		ensure_roles()
		self.user = make_user("sum-stream-a@example.com", (ROLE_USER, "System Manager"))
		self.other = make_user("sum-stream-b@example.com", (ROLE_USER,))  # no read right on the ToDo
		doc = frappe.get_doc(
			{"doctype": "ToDo", "description": "Call the supplier", "allocated_to": self.user}
		)
		self.todo = doc.insert(ignore_permissions=True).name

	def _run(self, user, fake, *, step=1.0, may_read=None):
		clock = Clock(step)
		real = stream.SummaryStream

		def make(*a, **kw):
			return real(*a, clock=clock, **kw)

		with (
			patch("compass_ai.providers.ai_state", return_value=ACTIVE),
			patch("compass_ai.providers.client", return_value=CONFIG),
			patch(CONNECT, return_value=fake),
			patch("compass_ai.summary.service.usage.record"),
			patch("compass_ai.summary.service.SummaryStream", side_effect=make),
			patch(PUBLISH) as pub,
			as_user(user),
		):
			if may_read is None:
				service.run("ToDo", self.todo, user, "req-1")
			else:
				with patch.object(service, "may_read", side_effect=may_read):
					service.run("ToDo", self.todo, user, "req-1")
		return [c.kwargs for c in pub.call_args_list]

	def _split(self, events):
		deltas = [e for e in events if e["event"] == DELTA]
		done = [e for e in events if e["event"] == DONE]
		return deltas, done

	def test_deltas_in_order_and_sum_equals_done_text(self):
		events = self._run(self.user, FakeLLM([_turn("Das ist ", "eine ", "kurze Zusammenfassung.")]))
		deltas, done = self._split(events)
		self.assertGreater(len(deltas), 1)
		self.assertEqual([d["message"]["seq"] for d in deltas], list(range(len(deltas))))
		self.assertEqual(events[-1]["event"], DONE)  # the end event closes the series
		for d in deltas:
			self.assertEqual(d["user"], self.user)
			self.assertNotIn("after_commit", d)
			self.assertEqual(d["message"]["doctype"], "ToDo")
			self.assertEqual(d["message"]["name"], self.todo)
			self.assertEqual(d["message"]["request_id"], "req-1")
		joined = "".join(d["message"]["text"] for d in deltas)
		self.assertEqual(joined.strip(), done[0]["message"]["text"])

	def test_fast_stream_is_bundled(self):
		events = self._run(self.user, FakeLLM([_turn("a", "b", "c", "d")]), step=0.0001)
		deltas, done = self._split(events)
		self.assertEqual(len(deltas), 1)
		self.assertEqual(deltas[0]["message"]["text"], "abcd")
		self.assertEqual(done[0]["message"]["text"], "abcd")

	def test_reasoning_is_never_a_delta(self):
		fake = FakeLLM([_turn("Ergebnis", reasoning=("geheimes Denken", "mehr Denken"))])
		events = self._run(self.user, fake)
		deltas, done = self._split(events)
		self.assertNotIn("Denken", str([d["message"] for d in deltas]))
		self.assertEqual("".join(d["message"]["text"] for d in deltas), "Ergebnis")
		self.assertEqual(done[0]["message"]["text"], "Ergebnis")

	def test_retry_sends_reset_then_new_text(self):
		fake = FakeLLM([_turn("  ", reasoning=("denke",)), _turn("Fertig")])
		events = self._run(self.user, fake)
		deltas, done = self._split(events)
		resets = [d for d in deltas if d["message"].get("reset")]
		self.assertEqual(len(resets), 1)
		self.assertEqual(resets[0]["message"]["text"], "")
		self.assertEqual([d["message"]["seq"] for d in deltas], list(range(len(deltas))))
		after = deltas[deltas.index(resets[0]) + 1 :]
		self.assertEqual("".join(d["message"]["text"] for d in after), "Fertig")
		self.assertEqual(done[0]["message"]["text"], "Fertig")

	def test_user_without_read_right_gets_no_delta(self):
		fake = FakeLLM([_turn("geheim")])
		events = self._run(self.other, fake)
		deltas, done = self._split(events)
		self.assertEqual(deltas, [])
		self.assertEqual(fake.calls, [])
		self.assertEqual(done[0]["message"]["error_kind"], "not_permitted")
		self.assertEqual(done[0]["user"], self.other)

	def test_access_lost_mid_stream_stops_deltas_and_ends_not_permitted(self):
		# calls to may_read: job start, the first delta check, then (5 s later) the next check fails
		answers = iter([True, True, False, False])
		fake = FakeLLM([_turn("eins ", "zwei ", "drei ", "vier ", "fünf")])
		events = self._run(self.user, fake, step=3.0, may_read=lambda *a, **k: next(answers))
		deltas, done = self._split(events)
		self.assertGreaterEqual(len(deltas), 1)
		self.assertLess(len(deltas), 5)
		self.assertEqual(done[0]["message"]["error_kind"], "not_permitted")
		self.assertNotIn("text", done[0]["message"])
		self.assertEqual(events[-1]["event"], DONE)

	def test_read_check_is_throttled(self):
		calls = []

		def counting(*a, **k):
			calls.append(1)
			return True

		self._run(self.user, FakeLLM([_turn(*["x "] * 20)]), step=0.2, may_read=counting)
		# 20 parts, 0.2 s apart: far fewer checks than deltas (start + first delta + final end check)
		self.assertLessEqual(len(calls), 8)

	def test_delta_publish_failure_never_reaches_the_job(self):
		with patch(PUBLISH, side_effect=RuntimeError("redis down")):
			s = stream.SummaryStream(self.user, "r", "ToDo", self.todo, lambda: True)
			s.add("x")
			s.flush()
