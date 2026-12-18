from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.constants import ROLE_USER
from compass_ai.exceptions import ProviderTimeout
from compass_ai.install import ensure_roles
from compass_ai.summary import service
from compass_ai.tests.helpers import allow_records, as_user, make_user
from compass_ai.tests.llm_mock import FakeLLM, text_turn
from compass_ai.types import AIState, ProviderConfig

CONNECT = "compass_ai.summary.service.connect"
PUBLISH = "compass_ai.summary.service.frappe.publish_realtime"
CONFIG = ProviderConfig("prov", "https://x.example.com/v1", "m", "chat", api_key="k")
ACTIVE = AIState("active", "off_ai")


def _run(todo, user, fake, **kw):
	with (
		patch("compass_ai.providers.ai_state", return_value=kw.get("state", ACTIVE)),
		patch("compass_ai.providers.client", return_value=CONFIG),
		patch(CONNECT, return_value=fake),
		patch("compass_ai.summary.service.usage.record") as record,
		patch("compass_ai.summary.service.usage.count_error") as count_error,
		patch(PUBLISH) as pub,
		as_user(user),
	):
		service.run("ToDo", todo, user, "req-1")
	return pub, record, count_error


class TestSummaryService(IntegrationTestCase):
	def setUp(self):
		allow_records(self, "frappe")
		ensure_roles()
		self.user = make_user("p26-a@example.com", (ROLE_USER, "System Manager"))
		doc = frappe.get_doc({"doctype": "ToDo", "description": "Call the supplier about delivery"})
		self.todo = doc.insert(ignore_permissions=True).name

	def _payload(self, pub):
		done = [c for c in pub.call_args_list if c.kwargs["event"] == "compass_ai:summary_done"]
		self.assertEqual(len(done), 1)
		return done[0].kwargs

	def test_success_goes_only_to_requester(self):
		fake = FakeLLM([text_turn("  Short summary  ", 100, 20)])
		pub, record, _ = _run(self.todo, self.user, fake)
		kw = self._payload(pub)
		self.assertEqual(kw["event"], "compass_ai:summary_done")
		self.assertEqual(kw["user"], self.user)
		self.assertTrue(kw["after_commit"])
		self.assertEqual(
			kw["message"],
			{
				"request_id": "req-1",
				"doctype": "ToDo",
				"name": self.todo,
				"status": "done",
				"text": "Short summary",
			},
		)
		record.assert_called_once_with(self.user, "prov", 100, 20)
		messages, options = fake.calls[0]
		self.assertEqual(options.tools, ())
		self.assertIn("<untrusted", messages[1].content)
		self.assertIn("Call the supplier", messages[1].content)
		self.assertNotIn("Call the supplier", messages[0].content)
		self.assertTrue(fake.closed)

	def test_missing_usage_numbers_are_estimated(self):
		fake = FakeLLM([text_turn("abc", 0, 0)])
		_, record, _ = _run(self.todo, self.user, fake)
		args = record.call_args.args
		self.assertGreater(args[2], 0)
		self.assertEqual(args[3], 1)

	def test_provider_error_counts_and_sends_error_kind(self):
		fake = FakeLLM([ProviderTimeout("t")])
		pub, record, count_error = _run(self.todo, self.user, fake)
		self.assertEqual(self._payload(pub)["message"]["error_kind"], "provider_error")
		self.assertNotIn("text", self._payload(pub)["message"])
		count_error.assert_called_once_with("prov")
		record.assert_not_called()

	def test_empty_answer_is_retried_once_then_counted_as_provider_error(self):
		fake = FakeLLM([text_turn("  ", 5, 0), text_turn("  ", 5, 0)])
		pub, record, _ = _run(self.todo, self.user, fake)
		self.assertEqual(self._payload(pub)["message"]["error_kind"], "provider_error")
		record.assert_called_once()

	def test_empty_answer_then_text_succeeds(self):
		fake = FakeLLM([text_turn("  ", 5, 0), text_turn("Fertig", 5, 3)])
		pub, record, _ = _run(self.todo, self.user, fake)
		self.assertEqual(self._payload(pub)["message"]["text"], "Fertig")
		record.assert_called_once()

	def test_empty_document_makes_no_model_call(self):
		frappe.db.set_value("ToDo", self.todo, "description", "")
		fake = FakeLLM([text_turn("x")])
		with patch("compass_ai.summary.service.flatten", return_value=[]):
			pub, record, _ = _run(self.todo, self.user, fake)
		self.assertEqual(self._payload(pub)["message"]["error_kind"], "empty")
		self.assertEqual(fake.calls, [])
		record.assert_not_called()

	def test_too_long_makes_no_model_call(self):
		fake = FakeLLM([text_turn("x")])
		with patch("compass_ai.summary.service.flatten", return_value=[("A", "x" * 30_000)]):
			pub, record, _ = _run(self.todo, self.user, fake)
		self.assertEqual(self._payload(pub)["message"]["error_kind"], "too_long")
		self.assertEqual(fake.calls, [])
		record.assert_not_called()

	def test_ai_off(self):
		fake = FakeLLM()
		pub, _, _ = _run(self.todo, self.user, fake, state=AIState("off_disabled", "off_ai"))
		self.assertEqual(self._payload(pub)["message"]["error_kind"], "ai_off")
		self.assertEqual(fake.calls, [])

	def test_job_for_other_session_user_raises_without_model_call(self):
		fake = FakeLLM([text_turn("x")])
		with patch(CONNECT, return_value=fake), patch(PUBLISH) as pub:
			with as_user("Administrator"), self.assertRaises(frappe.PermissionError):
				service.run("ToDo", self.todo, self.user, "r")
		self.assertEqual(fake.calls, [])
		pub.assert_not_called()

	def test_permission_lost_before_send_sends_not_permitted(self):
		with patch(PUBLISH) as pub, patch.object(service, "may_read", return_value=False):
			service.publish_result(self.user, "r", "ToDo", self.todo, text="secret text")
		message = self._payload(pub)["message"]
		self.assertEqual((message["status"], message["error_kind"]), ("error", "not_permitted"))
		self.assertNotIn("text", message)

	def test_publish_result_needs_exactly_one_of_text_and_error(self):
		with self.assertRaises(ValueError):
			service.publish_result(self.user, "r", "ToDo", self.todo)
		with self.assertRaises(ValueError):
			service.publish_result(self.user, "r", "ToDo", self.todo, text="a", error_kind="b")

	def test_publish_failure_never_reaches_the_job(self):
		with patch(PUBLISH, side_effect=RuntimeError("redis down")):
			service.publish_result(self.user, "r", "ToDo", self.todo, error_kind="internal")

	def test_may_read_is_false_for_missing_document(self):
		self.assertFalse(service.may_read("ToDo", "does-not-exist-p26", self.user))

	def test_enqueue_arguments(self):
		with patch("compass_ai.summary.service.frappe.enqueue") as enq:
			res = service.enqueue_summary("ToDo", self.todo, self.user)
		kw = enq.call_args.kwargs
		self.assertEqual(res["status"], "queued")
		self.assertEqual(kw["job_id"], f"compass_sum:ToDo:{self.todo}:{self.user}")
		self.assertTrue(kw["deduplicate"])
		self.assertEqual((kw["queue"], kw["timeout"]), ("long", 300))
		self.assertEqual(kw["user"], self.user)

	def test_is_summary_enabled(self):
		settings = frappe.get_doc("Compass Settings")
		before = list(settings.get("summary_doctypes") or [])
		self.assertFalse(service.is_summary_enabled("Nope DocType"))
		with patch("compass_ai.summary.service.frappe.get_cached_doc") as cached:
			cached.return_value = frappe._dict(summary_doctypes=[frappe._dict(document_type="Note")])
			self.assertTrue(service.is_summary_enabled("ToDo"))
			self.assertFalse(service.is_summary_enabled("Note"))  # on the block list
			self.assertFalse(service.is_summary_enabled("Compass Skill"))
			self.assertFalse(service.is_summary_enabled("System Settings"))  # single
		self.assertEqual(len(settings.get("summary_doctypes") or []), len(before))
