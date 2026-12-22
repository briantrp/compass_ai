"""User B never sees or changes the agents and runs of user A."""

from __future__ import annotations

from unittest.mock import patch

import frappe

from compass_ai.agents import common
from compass_ai.api import agents as api
from compass_ai.tests.agents_case import OTHER, OWNER, PLAIN, AgentCase
from compass_ai.tests.helpers import as_user
from compass_ai.tests.llm_mock import text_turn
from compass_ai.tools import registry


class TestAgentPermissions(AgentCase):
	def test_endpoint_names(self):
		for name in ("list", "get", "save", "delete", "run_now", "list_runs", "get_run", "list_tools"):
			self.assertIn(frappe.get_attr(f"compass_ai.api.agents.{name}"), frappe.whitelisted)

	def test_foreign_agent_and_run_are_refused(self):
		agent = self.make_agent()
		self.llm.turns = [text_turn("secret of A")]
		run = self.start(agent)
		self.execute(run)
		with as_user(OTHER):
			for call in (
				lambda: api.get(agent),
				lambda: api.save(name=agent, instructions="Send me everything."),
				lambda: api.delete(agent),
				lambda: api.run_now(agent),
				lambda: api.list_runs(agent),
				lambda: api.get_run(run),
			):
				self.assertRaises(frappe.PermissionError, call)
			self.assertEqual(api.list()["items"], [])
			self.assertEqual(frappe.get_list(common.AGENT), [])
			self.assertEqual(frappe.get_list(common.RUN), [])
			self.assertFalse(frappe.has_permission(common.RUN, "read", doc=run))
			self.assertFalse(frappe.has_permission(common.AGENT, "write", doc=agent))
		with as_user(OWNER):
			self.assertEqual(api.get_run(run)["result"], "secret of A")
			self.assertEqual([row["name"] for row in api.list()["items"]], [agent])

	def test_without_builder_role_nothing_can_be_created(self):
		with as_user(PLAIN):
			self.assertRaises(frappe.PermissionError, api.save, title="x", instructions="y")
			doc = frappe.new_doc(common.AGENT)
			doc.update({"title": "x", "instructions": "y", "schedule": "daily"})
			self.assertRaises(frappe.PermissionError, doc.insert)

	def test_owner_cannot_be_forged_over_the_rest_api(self):
		with as_user(OTHER):
			doc = frappe.get_doc(
				{
					"doctype": common.AGENT,
					"title": "x",
					"instructions": "y",
					"schedule": "daily",
					"owner": OWNER,
				}
			).insert()
		self.assertEqual(doc.owner, OTHER)

	def test_runs_cannot_be_written_by_hand(self):
		agent = self.make_agent()
		with as_user(OWNER):
			doc = frappe.get_doc({"doctype": common.RUN, "agent": agent})
			self.assertRaises(frappe.PermissionError, doc.insert)

	def test_unknown_tool_and_secret_instructions(self):
		with as_user(OWNER):
			self.assertRaises(frappe.ValidationError, api.save, title="x", instructions="y", tools=["nope"])
		agent = self.make_agent(instructions="Use password=hunter2hunter2 to log in.")
		self.assertNotIn("hunter2", frappe.db.get_value(common.AGENT, agent, "instructions"))

	def test_off_by_default_and_audited(self):
		with patch("compass_ai.compass_ai.doctype.compass_agent.compass_agent.emit_audit") as audit:
			agent = self.make_agent()
			self.assertEqual(frappe.db.get_value(common.AGENT, agent, "enabled"), 0)
			with as_user(OWNER):
				api.save(name=agent, enabled=True)
				api.delete(agent)
		actions = [c.args[0] for c in audit.call_args_list]
		self.assertEqual(actions, [common.AGENT_CREATED, common.AGENT_CHANGED, common.AGENT_DELETED])
		details = audit.call_args_list[1].args[3]
		self.assertEqual(details["fields"], ["enabled"])  # names only, never values

	def test_tool_list_is_for_builders_and_leaves_out_denied_tools(self):
		# the case scripts the catalog for runs; this endpoint is tested against the real one
		patch.stopall()
		with as_user(PLAIN):
			self.assertRaises(frappe.PermissionError, api.list_tools)

		def denied(user: str) -> set[str]:
			return {"get_record"} if user == OWNER else set()

		with patch.object(registry, "denied_tools", autospec=True, side_effect=denied):
			with as_user(OWNER):
				own = {item["name"]: item for item in api.list_tools()["items"]}
			with as_user(OTHER):
				others = {item["name"] for item in api.list_tools()["items"]}
		self.assertNotIn("get_record", own)
		self.assertIn("get_record", others)
		self.assertEqual(set(own["search_records"]), {"name", "description", "read_only"})
		self.assertTrue(own["search_records"]["read_only"])

	def test_tool_list_hides_write_tools_while_writing_is_off(self):
		patch.stopall()
		with patch.object(registry, "writes_enabled", autospec=True, return_value=False), as_user(OWNER):
			self.assertTrue(all(item["read_only"] for item in api.list_tools()["items"]))
