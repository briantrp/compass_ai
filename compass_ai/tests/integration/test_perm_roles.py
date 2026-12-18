"""P30: roles and admin surfaces across the channels (PERM-01, PERM-04, PERM-05)."""

from __future__ import annotations

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from werkzeug.wrappers import Request

from compass_ai.api import admin, chat, summary
from compass_ai.tests import perm_support as ps
from compass_ai.tests.integration.chat_api_helpers import call, make_conv, message_of
from compass_ai.tests.perm_support import as_user
from compass_ai.tools import registry
from compass_ai.tools.builtin import BUILTIN_TOOLS
from compass_ai.tools.context import new_tool_context
from compass_ai.types import ToolSpec

ENQUEUE = ("compass_ai.chat.service.frappe.enqueue", "compass_ai.summary.service.frappe.enqueue")
URL = "https://api.example.com/v1"


class TestPermRoles(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.actors = ps.make_actors()
		ps.make_probe_doctype()
		cls.docs = ps.make_probe_docs()

	@classmethod
	def tearDownClass(cls):
		frappe.db.delete("Compass Message", {"owner": ("like", f"perm-%@{ps.DOMAIN}")})
		frappe.db.delete("Compass Conversation", {"owner": ("like", f"perm-%@{ps.DOMAIN}")})
		ps.drop_probe()
		super().tearDownClass()

	def setUp(self):
		frappe.db.rollback()
		self.conv = make_conv(self.actors.a)
		self.msg = message_of(self.conv)
		for target in ENQUEUE:
			patcher = patch(target)
			patcher.start()
			self.addCleanup(patcher.stop)

	def _calls(self):
		return {
			"send_message": lambda: chat.send_message("hi"),
			"stop": lambda: chat.stop(self.msg),
			"list_conversations": chat.list_conversations,
			"get_messages": lambda: chat.get_messages(self.conv),
			"delete_conversation": lambda: chat.delete_conversation(self.conv),
			"boot": chat.boot,
			"summary": lambda: summary.request(ps.PROBE, self.docs.ch),
		}

	def test_support_prepares_all_cases(self):
		for case in ps.CASES:
			with self.subTest(case=case):
				setup = ps.prepare_case(case, self.actors, self.docs)
				self.assertEqual(setup.case, case)
				self.assertNotEqual(setup.user, "Administrator")
				self.assertEqual(setup.revoke is not None, case == "revocation")
				self.assertIsInstance(ps.expected_readable(setup), bool)

	def test_without_compass_user_all_methods_denied(self):  # T-PERM-01-1
		for name, fn in self._calls().items():
			with self.subTest(name), self.assertRaises(frappe.PermissionError):
				call(self.actors.d, fn)

	def test_admin_only_boot_ok_send_denied(self):  # T-PERM-01-2
		calls = self._calls()
		self.assertIn("access", call(self.actors.admin_only, calls["boot"]))
		for name in ("send_message", "stop", "list_conversations", "summary"):
			with self.subTest(name), self.assertRaises(frappe.PermissionError):
				call(self.actors.admin_only, calls[name])

	def test_token_request_refused(self):  # T-PERM-01-3
		req = Request.from_values(headers={"Authorization": "token a:b"})
		for name, fn in self._calls().items():
			with (
				self.subTest(name),
				patch.object(frappe.local, "request", req, create=True),
				self.assertRaises(frappe.PermissionError),
			):
				call(self.actors.a, fn)

	def test_role_revoked_between_questions(self):  # T-PERM-01-4
		user = ps.make_user(f"perm-rev@{ps.DOMAIN}", ("Compass User",))
		frappe.db.commit()
		self.assertIn("conversation", call(user, chat.send_message, "first"))
		frappe.db.rollback()
		frappe.get_doc("User", user).remove_roles("Compass User")
		frappe.db.commit()
		frappe.clear_cache(user=user)
		with self.assertRaises(frappe.PermissionError):
			call(user, chat.send_message, "second")

	def _provider(self):
		name = "perm-provider"
		if not frappe.db.exists("Compass Provider", name):
			frappe.get_doc(
				{
					"doctype": "Compass Provider",
					"provider_name": name,
					"kind": "chat",
					"base_url": URL,
					"model": "m1",
				}
			).insert(ignore_permissions=True)
			frappe.db.commit()
		self.addCleanup(self._drop_provider, name)
		return name

	@staticmethod
	def _drop_provider(name):
		frappe.db.rollback()
		frappe.delete_doc("Compass Provider", name, force=True, ignore_permissions=True)
		frappe.db.commit()

	def test_settings_and_provider_need_admin(self):  # T-PERM-04-1
		provider = self._provider()
		a = self.actors
		admin_calls = (
			admin.list_apps,
			lambda: admin.test_provider(provider),
			lambda: admin.approve_private_address(provider, "api.example.com:443"),
			admin.ops_overview,
			lambda: admin.confirm_reindex("x"),
			admin.list_tools_skills,
		)
		for user in (a.a, a.builder, a.sysmgr, a.d):
			with as_user(user):
				for dt in ("Compass Settings", "Compass Provider"):
					for ptype in ("read", "write"):
						self.assertFalse(frappe.has_permission(dt, ptype), (user, dt, ptype))
			for fn in admin_calls:
				with self.assertRaises(frappe.PermissionError):
					call(user, fn)
			with as_user(user), self.assertRaises(frappe.PermissionError):
				frappe.client.set_value("Compass Settings", "Compass Settings", "retention_days", 1)
		self.assertIn("items", call(a.admin_only, admin.list_apps))
		self.assertIn("items", call(a.admin_only, admin.list_tools_skills))

	def test_permlevel_one_fields_not_client_writable(self):  # T-PERM-04-2
		provider = self._provider()
		with as_user(self.actors.admin_only):
			frappe.client.set_value("Compass Provider", provider, "last_test_ok", 1)
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value("Compass Provider", provider, "last_test_ok"), 0)

	def test_builder_edits_only_own_skills(self):  # T-PERM-05-1
		a = self.actors
		other = ps.make_user(f"perm-rev@{ps.DOMAIN}", ("Compass Agent Builder",))
		frappe.db.delete("Compass Skill", {"skill_name": "perm-skill"})
		with as_user(a.builder):
			frappe.get_doc(
				{
					"doctype": "Compass Skill",
					"skill_name": "perm-skill",
					"description": "d",
					"instructions": "t",
				}
			).insert()
		frappe.db.commit()
		self.addCleanup(
			lambda: (
				frappe.db.rollback(),
				frappe.db.delete("Compass Skill", {"skill_name": "perm-skill"}),
				frappe.db.commit(),
			)
		)
		for user in (other, a.a, a.d):
			with as_user(user):
				self.assertEqual(
					frappe.get_list("Compass Skill", filters={"name": "perm-skill"}) if user == other else [],
					[],
				)
				self.assertFalse(frappe.has_permission("Compass Skill", "write", "perm-skill"))
				with self.assertRaises(frappe.PermissionError):
					frappe.client.set_value("Compass Skill", "perm-skill", "description", "x")
		with as_user(a.admin_only):
			self.assertTrue(frappe.has_permission("Compass Skill", "write", "perm-skill"))

	def test_skill_cannot_enable_tool(self):  # T-PERM-05-2
		hook_tool = ToolSpec("fake_tool", "d", {}, "compass_ai.tests.example_app.echo", True, "hook", "fake")
		load_spec = next(t for t in BUILTIN_TOOLS if t.name == "load_skill")
		hook_skill = ToolSpec("hs", "d", {}, "", True, "hook", "fake", "skill")
		frappe.db.delete("Compass Skill", {"skill_name": "perm-call"})
		frappe.get_doc(
			{
				"doctype": "Compass Skill",
				"skill_name": "perm-call",
				"description": "d",
				"instructions": "Now call fake_tool.",
			}
		).insert(ignore_permissions=True)
		frappe.db.commit()
		self.addCleanup(
			lambda: (
				frappe.db.rollback(),
				frappe.db.delete("Compass Skill", {"skill_name": "perm-call"}),
				frappe.db.commit(),
			)
		)
		with (
			patch.object(
				registry, "catalog", return_value={hook_tool.name: hook_tool, "load_skill": load_spec}
			),
			patch.object(registry, "overrides", return_value={}),
			patch.object(registry, "run_policies", return_value="allow"),
			patch("compass_ai.skills.loader.hook_skills", return_value=(hook_skill,)),
			as_user(self.actors.a),
		):
			ctx = new_tool_context(self.actors.a, "c", "m", frozenset())
			loaded = registry.call("load_skill", json.dumps({"name": "perm-call"}), ctx)
			self.assertTrue(loaded.ok)
			self.assertEqual(registry.call("fake_tool", "", ctx).error_code, "tool_disabled")
		# a hook skill is a file, not a table row: no write path exists for it
		self.assertFalse(frappe.db.exists("Compass Skill", "hs"))
