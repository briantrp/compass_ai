"""Write tools: propose, approve, edit, reject, expire."""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.utils import add_days, now_datetime

from compass_ai import audit
from compass_ai.actions import plans, service
from compass_ai.api import actions as api
from compass_ai.tests.action_case import NUMBERS, OWNER, SETTINGS, ActionCase, set_switch
from compass_ai.tests.helpers import as_user
from compass_ai.tools import registry

ACTION = "Compass Action"


class TestProposals(ActionCase):
	def test_proposal_writes_nothing_and_shows_old_and_new(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "New title"})
		self.assertEqual(self.title_of(doc), "Old title")
		with as_user(OWNER):
			action = api.get_action(name)
		self.assertEqual(action["status"], "pending")
		self.assertEqual(
			action["changes"],
			[
				{
					"fieldname": "title",
					"label": "Title",
					"old": "Old title",
					"new": "New title",
					"fieldtype": "Data",
				}
			],
		)
		self.assertEqual((action["message"], action["agent_run"], action["error"]), ("msg-1", "", ""))

	def test_approve_updates_once(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "New title"})
		result = self.approve(name)
		self.assertEqual((result["status"], result["error"]), ("executed", ""))
		self.assertEqual(self.title_of(doc), "New title")
		self.assertEqual(frappe.db.get_value(self.parent, doc.name, "modified_by"), OWNER)
		frappe.db.set_value(self.parent, doc.name, "title", "Later")
		with self.assertRaises(frappe.ValidationError):
			self.approve(name)
		self.assertEqual(self.title_of(doc), "Later")

	def test_reject_is_final(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "New title"})
		with as_user(OWNER):
			self.assertEqual(api.reject(name)["status"], "rejected")
		with self.assertRaises(frappe.ValidationError):
			self.approve(name)
		self.assertEqual(self.title_of(doc), "Old title")

	def test_comment_is_stored_as_text(self):
		doc = self.make_doc()
		text = 'Call <img src="https://x.invalid/a"> back\nsoon'
		result = self.call("add_comment", {"doctype": self.parent, "name": doc.name, "text": text})
		with as_user(OWNER):
			self.assertEqual(api.get_action(result.action)["text"], text)
		self.assertEqual(self.approve(result.action)["status"], "executed")
		content = frappe.db.get_value(
			"Comment", {"reference_name": doc.name, "comment_type": "Comment"}, "content"
		)
		self.assertNotIn("<img", content)
		self.assertIn("&lt;img", content)

	def test_create_draft(self):
		result = self.call("create_draft", {"doctype": self.parent, "values": {"title": "Draft one"}})
		self.assertFalse(frappe.db.exists(self.parent, {"title": "Draft one"}))
		done = self.approve(result.action)
		self.assertEqual(done["status"], "executed", done["error"])
		row = frappe.db.get_value(self.parent, done["reference_name"], ["owner", "docstatus", "title"])
		self.assertEqual(row, (OWNER, 0, "Draft one"))

	def test_edit_changes_values_but_not_fields_or_target(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "New title"})
		for payload in (
			{"changes": {"title": "x", "blocked_field": "y"}},
			{"changes": {"title": "x"}, "name": "other"},
			{"changes": {"title": "[redacted: IBAN]"}},
		):
			with self.assertRaises(frappe.ValidationError):
				self.approve(name, payload=payload)
			self.assertEqual(frappe.db.get_value(ACTION, name, "status"), "pending")
		done = self.approve(name, payload={"changes": {"title": "Edited"}})
		self.assertEqual(done["changes"][0]["new"], "Edited")
		self.assertEqual(self.title_of(doc), "Edited")

	def test_edited_numbers_sent_as_text(self):
		result = self.call("create_draft", {"doctype": NUMBERS, "values": {"qty": 1, "rate": 2.5, "ok": 0}})
		self.assertTrue(result.ok, result.data)
		with self.assertRaises(frappe.ValidationError):
			self.approve(result.action, payload={"values": {"qty": "two"}})
		done = self.approve(result.action, payload={"values": {"qty": "3", "rate": "4.5", "ok": "1"}})
		self.assertEqual(done["status"], "executed", done["error"])
		row = frappe.db.get_value(NUMBERS, done["reference_name"], ["qty", "rate", "ok"])
		self.assertEqual(row, (3, 4.5, 1))

	def test_repeated_call_gives_the_same_proposal(self):
		doc = self.make_doc()
		self.assertEqual(self.propose_update(doc, {"title": "N"}), self.propose_update(doc, {"title": "N"}))

	def test_failing_write_is_rolled_back_and_fails_the_action(self):
		result = self.call("create_draft", {"doctype": self.parent, "values": {"title": "Half written"}})
		real = plans.RUNNERS["create_draft"]

		def insert_then_refuse(plan):
			real(plan)
			raise frappe.ValidationError("A controller says <b>no</b>")

		with patch.dict(plans.RUNNERS, {"create_draft": insert_then_refuse}):
			done = self.approve(result.action)
		self.assertEqual((done["status"], done["error"]), ("failed", "A controller says no"))
		self.assertFalse(frappe.db.exists(self.parent, {"title": "Half written"}))

	def test_overdue_proposals_expire(self):
		doc = self.make_doc()
		first = self.propose_update(doc, {"title": "A"})
		second = self.propose_update(doc, {"title": "B"})
		for name in (first, second):
			frappe.db.set_value(ACTION, name, "expires_on", add_days(now_datetime(), -1))
		with as_user(OWNER):
			self.assertEqual(api.get_action(first)["status"], "expired")
		self.assertEqual(self.approve(first)["status"], "expired")
		service.expire_pending()
		self.assertEqual(frappe.db.get_value(ACTION, second, "status"), "expired")
		self.assertEqual(frappe.session.user, "Administrator")
		self.assertEqual(self.title_of(doc), "Old title")

	def test_audit_per_transition_without_values(self):
		doc = self.make_doc()
		with patch.object(audit, "emit_audit", autospec=True) as emit:
			self.approve(self.propose_update(doc, {"title": "Very secret value"}))
		actions = [c.args[0] for c in emit.call_args_list if c.args[1] == ACTION]
		self.assertEqual(
			actions,
			[audit.TOOL_ACTION_PROPOSED, audit.TOOL_ACTION_APPROVED, audit.TOOL_ACTION_EXECUTED],
		)
		self.assertNotIn("Very secret value", str(emit.call_args_list))

	def test_decided_hook_gets_the_action_and_may_fail(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "New title"})
		seen: list[dict] = []

		def hook(action):
			seen.append(action)
			raise RuntimeError("consumer bug")

		real_hooks, real_attr = frappe.get_hooks, frappe.get_attr
		with (
			patch.object(
				frappe,
				"get_hooks",
				lambda hook_name=None, *a, **k: (
					["t.hook"] if hook_name == service.DECIDED_HOOK else real_hooks(hook_name, *a, **k)
				),
			),
			patch.object(frappe, "get_attr", lambda path: hook if path == "t.hook" else real_attr(path)),
		):
			self.assertEqual(self.approve(name)["status"], "executed")
		self.assertEqual([a["status"] for a in seen], ["executed"])
		self.assertEqual(self.title_of(doc), "New title")

	def test_list_filters(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "N"})
		with as_user(OWNER):
			self.assertEqual([a["name"] for a in api.list_actions(conversation="conv-1")], [name])
			self.assertEqual(api.list_actions(conversation="conv-2"), [])
			self.assertEqual(api.list_actions(status="executed"), [])
			with self.assertRaises(frappe.ValidationError):
				api.list_actions(status="nope")


class TestSwitch(ActionCase):
	def test_off_by_default_and_refused(self):
		field = frappe.get_meta("Compass Settings").get_field("write_actions_enabled")
		self.assertEqual(field.default, "0")
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "N"})
		set_switch(False)
		with as_user(OWNER):
			self.assertFalse([s for s in registry.offered(False) if not s.read_only])
		args = {"doctype": self.parent, "name": doc.name, "changes": {"title": "N"}}
		self.assertEqual(self.call("update_document", args).error_code, "tool_disabled")
		self.assert_refused_and_pending(name, "Write actions are switched off on this site.")
		self.assertEqual(self.title_of(doc), "Old title")

	def assert_refused_and_pending(self, name: str, message: str, payload: dict | None = None) -> None:
		with (
			patch.object(audit, "emit_audit", autospec=True) as emit,
			self.assertRaisesRegex(frappe.ValidationError, message),
		):
			self.approve(name, payload=payload)
		emit.assert_not_called()
		row = frappe.db.get_value(ACTION, name, ["status", "decided_on", "error"], as_dict=True)
		self.assertEqual((row.status, row.decided_on, row.error or ""), ("pending", None, ""))

	def test_refused_approval_works_after_switching_on_again(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "N"})
		edited = {"changes": {"title": "Edited"}}
		set_switch(False)
		self.assert_refused_and_pending(name, "Write actions are switched off on this site.", edited)
		set_switch(True)
		self.assertEqual(self.approve(name, payload=edited)["status"], "executed")
		self.assertEqual(self.title_of(doc), "Edited")

	def test_compass_off_refuses_and_keeps_the_proposal(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "N"})
		frappe.db.set_single_value(SETTINGS, "enabled", 0)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		self.assert_refused_and_pending(name, "Compass is switched off on this site.")
		self.assertEqual(self.title_of(doc), "Old title")
		with as_user(OWNER):
			self.assertEqual(api.reject(name)["status"], "rejected")

	def test_changed_document_still_closes_the_proposal(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "N"})
		doc.reload()
		doc.title = "Changed meanwhile"
		doc.save(ignore_permissions=True)
		self.assertEqual(self.approve(name)["status"], "failed")

	def test_offered_when_on(self):
		with as_user(OWNER):
			names = {s.name for s in registry.offered(False) if not s.read_only}
		self.assertEqual(names, {"add_comment", "update_document", "create_draft"})

	def test_no_proposal_without_chat_or_agent_run(self):
		doc = self.make_doc()
		args = {"doctype": self.parent, "name": doc.name, "text": "x"}
		ctx = self.ctx(OWNER, conversation="", message="")
		self.assertEqual(self.call("add_comment", args, ctx=ctx).error_code, "unsupported")
