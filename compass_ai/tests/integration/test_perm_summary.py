"""P30: the summary request, job and result event for two users (PERM-03, PERM-07, API-07, NOTIF-01)."""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.api import summary
from compass_ai.summary import service
from compass_ai.tests import perm_support as ps
from compass_ai.tests.integration.chat_api_helpers import call
from compass_ai.tests.llm_mock import FakeLLM, text_turn
from compass_ai.types import AIState, ProviderConfig

PUBLISH = "compass_ai.summary.service.frappe.publish_realtime"
ENQUEUE = "compass_ai.summary.service.frappe.enqueue"
CONFIG = ProviderConfig("prov", "https://x.example.com/v1", "m", "chat", api_key="k")
ACTIVE = AIState("active", "off_ai")


class TestPermSummary(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.actors = ps.make_actors()
		ps.make_probe_doctype()
		cls.docs = ps.make_probe_docs()

	@classmethod
	def tearDownClass(cls):
		ps.drop_probe()
		super().tearDownClass()

	def setUp(self):
		frappe.db.rollback()

	def run_job(self, user: str, name: str):
		"""The job as the requester, with a scripted model. Returns (client, published kwargs)."""
		fake = FakeLLM([text_turn("A short summary.", 10, 5)])
		with (
			patch("compass_ai.providers.ai_state", return_value=ACTIVE),
			patch("compass_ai.providers.client", return_value=CONFIG),
			patch("compass_ai.summary.service.connect", return_value=fake),
			patch("compass_ai.summary.service.usage.record"),
			patch(PUBLISH) as pub,
			ps.as_user(user),
		):
			service.run(ps.PROBE, name, user, "req-1")
		# the delta events have their own tests (test_summary_stream), here only the end event counts
		return fake, [c.kwargs for c in pub.call_args_list if c.kwargs["event"] == service.EVENT]

	def test_summary_five_cases(self):  # T-PERM-03-11
		for case in ps.CASES:
			with self.subTest(case=case):
				setup = ps.prepare_case(case, self.actors, self.docs)
				readable = ps.expected_readable(setup)
				with patch(ENQUEUE) as enq:
					if readable:
						self.assertEqual(
							call(setup.user, summary.request, ps.PROBE, setup.name)["status"], "queued"
						)
						enq.assert_called_once()
					else:
						with self.assertRaises(frappe.PermissionError):
							call(setup.user, summary.request, ps.PROBE, setup.name)
						enq.assert_not_called()
				self.check_job(setup, readable)
				if setup.revoke:
					setup.revoke()
					self.check_job(setup, False)

	def check_job(self, setup: ps.CaseSetup, readable: bool) -> None:
		fake, events = self.run_job(setup.user, setup.name)
		self.assertEqual(len(events), 1)
		message = events[0]["message"]
		if not readable:
			self.assertEqual(fake.calls, [])  # no model call, nothing sent to the provider
			self.assertEqual((message["status"], message["error_kind"]), ("error", "not_permitted"))
			self.assertNotIn("text", message)
			return
		sent = "\n".join(m.content for m in fake.calls[0][0])
		self.assertEqual("note-" in sent, setup.sees_restricted)
		for secret in ps.SECRET_VALUES:
			self.assertNotIn(secret, sent)
		self.assertEqual(message["status"], "done")

	def test_summary_event_after_revocation(self):  # T-PERM-07-3
		setup = ps.prepare_case("revocation", self.actors, self.docs)
		setup.revoke()
		with patch(PUBLISH) as pub:
			service.publish_result(setup.user, "r", ps.PROBE, setup.name, text="Summary of beta-de")
		message = pub.call_args.kwargs["message"]
		self.assertEqual((message["status"], message["error_kind"]), ("error", "not_permitted"))
		self.assertNotIn("beta-de", str(message))

	def test_summary_event_only_to_requester(self):  # T-PERM-03-13
		setup = ps.prepare_case("baseline", self.actors, self.docs)
		_fake, events = self.run_job(setup.user, setup.name)
		self.assertEqual(events[0]["user"], setup.user)
		self.assertTrue(events[0]["after_commit"])
		self.assertEqual(events[0]["event"], service.EVENT)
		self.assertEqual(events[0]["room"], f"user:{setup.user}")
		for key in ("task_id", "doctype_room", "docname"):
			self.assertNotIn(key, events[0])
