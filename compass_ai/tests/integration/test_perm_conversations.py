"""P30: conversations, context, sources and the realtime stream (PERM-02, PERM-03, PERM-06, PERM-07)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, create_autospec, patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.api import chat
from compass_ai.chat import context, loop, service
from compass_ai.chat.stream import StreamPublisher
from compass_ai.tests import perm_support as ps
from compass_ai.tests.integration.chat_api_helpers import ACTIVE, call, make_conv, message_of
from compass_ai.tests.llm_mock import FakeLLM, text_turn
from compass_ai.tests.perm_support import as_user
from compass_ai.tools import registry
from compass_ai.types import ProviderConfig

CONV, MSG = "Compass Conversation", "Compass Message"
LIKE = {"owner": ("like", f"perm-%@{ps.DOMAIN}")}


class TestPermConversations(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.actors = ps.make_actors()
		ps.make_probe_doctype()
		cls.docs = ps.make_probe_docs()

	@classmethod
	def tearDownClass(cls):
		frappe.db.rollback()
		frappe.db.delete(MSG, LIKE)
		frappe.db.delete(CONV, LIKE)
		ps.drop_probe()
		super().tearDownClass()

	def setUp(self):
		frappe.db.rollback()
		for target in ("compass_ai.chat.service.frappe.enqueue",):
			patcher = patch(target)
			patcher.start()
			self.addCleanup(patcher.stop)

	def cases(self, check) -> None:
		for case in ps.CASES:
			with self.subTest(case=case):
				check(ps.prepare_case(case, self.actors, self.docs))

	def test_foreign_conversation_same_error_as_missing(self):  # T-PERM-02-1
		conv = make_conv(self.actors.a)
		msg = message_of(conv)
		pairs = (
			(lambda n: chat.get_messages(n), conv, "nope"),
			(lambda n: chat.stop(n), msg, "nope"),
			(lambda n: chat.delete_conversation(n), conv, "nope"),
		)
		for fn, real, fake in pairs:
			with self.assertRaises(frappe.PermissionError) as foreign:
				call(self.actors.b, fn, real)
			with self.assertRaises(frappe.PermissionError) as missing:
				call(self.actors.b, fn, fake)
			self.assertEqual(
				(type(foreign.exception), str(foreign.exception)),
				(type(missing.exception), str(missing.exception)),
			)
		self.assertTrue(frappe.db.exists(CONV, conv))

	def test_admins_read_nothing(self):  # T-PERM-02-2
		conv = make_conv(self.actors.a)
		frappe.db.commit()
		both = ps.make_user(f"perm-rev@{ps.DOMAIN}", ("Compass User", "Compass Admin", "System Manager"))
		a = self.actors
		for user in (a.admin_only, a.sysmgr, a.builder):
			with as_user(user):
				try:
					rows = frappe.get_list(CONV, filters={"name": conv})
				except frappe.PermissionError:
					rows = []
				self.assertEqual(rows, [], user)
				with self.assertRaises(frappe.PermissionError):
					frappe.client.get(CONV, conv)
		listed = call(both, chat.list_conversations)
		self.assertNotIn(conv, [i["name"] for i in listed["items"]])
		with as_user(both), self.assertRaises(frappe.PermissionError):
			frappe.client.get(CONV, conv)

	def test_share_of_conversation_blocked(self):  # T-PERM-02-3
		conv = make_conv(self.actors.a)
		msg = message_of(conv)
		for dt, name in ((CONV, conv), (MSG, msg)):
			with self.assertRaises(frappe.PermissionError):
				frappe.share.add(dt, name, self.actors.b, read=1)
			share = frappe.get_doc(
				{
					"doctype": "DocShare",
					"user": self.actors.b,
					"share_doctype": dt,
					"share_name": name,
					"read": 1,
				}
			)
			with self.assertRaises(frappe.PermissionError):
				share.insert(ignore_permissions=True)

	def test_client_cannot_forge_messages(self):  # T-PERM-02-4
		conv = make_conv(self.actors.a)
		msg = message_of(conv)
		doc = {"doctype": MSG, "conversation": conv, "role": "assistant", "status": "done", "content": "x"}
		with as_user(self.actors.a):
			with self.assertRaises(frappe.PermissionError):
				frappe.client.insert(doc)
			with self.assertRaises(frappe.PermissionError):
				frappe.client.set_value(MSG, msg, "content", "forged")
		self.assertNotEqual(frappe.db.get_value(MSG, msg, "content"), "forged")

	def test_context_denied_and_blocked_fields(self):  # T-PERM-03-12
		def check(setup):
			args = {"conversation": None, "context_doctype": ps.PROBE, "context_name": setup.name}
			if not ps.expected_readable(setup):
				with self.assertRaises(frappe.PermissionError):
					call(setup.user, chat.send_message, "q", **args)
				return
			self.assertIn("conversation", call(setup.user, chat.send_message, "q", **args))
			frappe.db.rollback()
			conv = make_conv(setup.user, context=(ps.PROBE, setup.name))
			with as_user(setup.user):
				text = context.build_context(frappe.get_doc(CONV, conv), setup.user)[0].text
			self.assertEqual("note-" in text, setup.sees_restricted)
			for secret in ps.SECRET_VALUES:
				self.assertNotIn(secret, text)
			with ps.settings_override(field_blocks=[{"document_type": ps.PROBE, "fieldname": "body"}]):
				with as_user(setup.user):
					blocked = context.build_context(frappe.get_doc(CONV, conv), setup.user)[0].text
			self.assertNotIn(frappe.db.get_value(ps.PROBE, setup.name, "body"), blocked)

		self.cases(check)

	def _run_turn_events(self, owner: str) -> list[dict]:
		calls: MagicMock = create_autospec(frappe.publish_realtime)
		config = ProviderConfig("p", "https://x.invalid", "m", "chat", "k")
		with (
			patch.object(loop.providers, "ai_state", return_value=ACTIVE),
			patch.object(loop.providers, "client", return_value=config),
			patch.object(loop, "connect", return_value=FakeLLM([text_turn("Hello")])),
			patch.object(loop.registry, "offered", return_value=()),
			patch.object(loop.usage, "check_budget"),
			patch.object(loop.usage, "record"),
			patch.object(loop.extensions, "prompt_contributions", return_value=()),
			patch.object(loop, "StreamPublisher", lambda u, c, m: StreamPublisher(u, c, m, send=calls)),
			patch("frappe.enqueue"),
		):
			with as_user(owner):
				start = service.start_turn(
					owner, "Q?", conversation=None, context_doctype=None, context_name=None
				)
			frappe.db.commit()
			self.start = start
			with as_user(owner):
				loop.run_turn(start.assistant_message)
		return [c.kwargs for c in calls.call_args_list]

	def test_stream_events_go_to_owner_only(self):  # T-PERM-03-10
		events = self._run_turn_events(self.actors.a)
		self.assertGreaterEqual(len(events), 3)
		for kw in events:
			self.assertEqual(kw["user"], self.actors.a)
			self.assertNotIn("task_id", kw)
			self.assertEqual(kw["room"], f"user:{self.actors.a}")

	def test_owner_job_check(self):  # T-PERM-03-7
		conv = make_conv(self.actors.a, running=True)
		frappe.db.commit()
		with patch.object(loop.service, "load_turn") as load, as_user(self.actors.b):
			with self.assertRaises(frappe.PermissionError):
				loop.run_turn(message_of(conv, "assistant"))
		load.assert_not_called()

	def test_list_hides_unreadable_context(self):  # T-PERM-06-1
		def check(setup):
			conv = make_conv(setup.user, context=(ps.PROBE, setup.name))

			def shown():
				items = call(setup.user, chat.list_conversations)["items"]
				return next(i for i in items if i["name"] == conv)["context_name"]

			self.assertEqual(shown(), setup.name if ps.expected_readable(setup) else None)
			if setup.revoke:
				setup.revoke()
				self.assertIsNone(shown())

		self.cases(check)

	def test_sources_revalidated(self):  # T-PERM-06-2
		def check(setup):
			conv = make_conv(setup.user)
			src = [{"n": 1, "doctype": ps.PROBE, "docname": setup.name, "label": "old"}]
			frappe.db.set_value(MSG, message_of(conv), "sources", json.dumps(src))
			rows = call(setup.user, chat.get_messages, conv)["items"]
			got = next(r for r in rows if r["role"] == "assistant")["sources"]
			if ps.expected_readable(setup):
				self.assertTrue(got[0]["accessible"])
			else:
				self.assertEqual(got, [{"n": 1, "accessible": False}])  # no name, no title
			# the stream event only lists what a tool really opened for this user
			frappe.db.commit()
			with as_user(setup.user):
				ctx = ps.tool_ctx(setup.user)
				registry.call("get_record", json.dumps({"doctype": ps.PROBE, "name": setup.name}), ctx)
			listed = [s.docname for s in ctx.sources.as_list()]
			self.assertEqual(listed, [setup.name] if ps.expected_readable(setup) else [])

		self.cases(check)

	def test_context_lost_after_revocation(self):  # T-PERM-07-2
		setup = ps.prepare_case("revocation", self.actors, self.docs)
		conv = make_conv(setup.user, context=(ps.PROBE, setup.name))
		frappe.db.commit()
		first = call(setup.user, chat.send_message, "one", conversation=conv)
		self.assertEqual(first["conversation"], conv)
		frappe.db.rollback()
		setup.revoke()
		with self.assertRaises(frappe.ValidationError) as ctx:
			call(setup.user, chat.send_message, "two", conversation=conv)
		self.assertTrue(str(ctx.exception).startswith("context_lost:"))
