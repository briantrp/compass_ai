"""A run with proposals waits, and ends when all of them are decided. Real registry and service."""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.utils import add_days, now_datetime

from compass_ai.actions import service, store
from compass_ai.agents import common, model_loop, scheduler
from compass_ai.api import agents as api
from compass_ai.tests.agents_case import OTHER, OWNER, AgentCase
from compass_ai.tests.helpers import allow_records, as_user
from compass_ai.tests.llm_mock import text_turn, tool_turn


class TestAgentApprovals(AgentCase):
	def waiting_run(self, proposals: int = 2) -> tuple[str, list[str]]:
		run = self.start(self.make_agent())
		names = [self.proposal(run) for _i in range(proposals)]
		self.llm.turns = [text_turn("Two reminders proposed.")]
		self.assertEqual(self.execute(run).status, "waiting_approval")
		return run, names

	def proposal(self, run: str) -> str:
		with as_user(OWNER), store.writing():
			doc = frappe.get_doc(
				{
					"doctype": common.ACTION,
					"tool": "add_comment",
					"status": "pending",
					"agent_run": run,
					"expires_on": add_days(now_datetime(), 7),
					"payload": "{}",
					"preview": "{}",
				}
			).insert(ignore_permissions=True)
		frappe.db.commit()
		return doc.name

	def tearDown(self):
		frappe.db.rollback()
		frappe.db.delete(common.ACTION, {"owner": OWNER})
		super().tearDown()

	def status(self, run: str) -> str:
		return frappe.db.get_value(common.RUN, run, "status")

	def test_done_only_when_all_are_decided(self):
		run, names = self.waiting_run()
		with as_user(OWNER):
			service.reject(names[0])
			self.assertEqual(self.status(run), "waiting_approval")
			self.assertRaises(frappe.ValidationError, api.run_now, api.get_run(run)["agent"])
			service.reject(names[1])
		self.assertEqual(self.status(run), "done")
		with as_user(OWNER):
			self.assertEqual(sorted(a["name"] for a in api.get_run(run)["actions"]), sorted(names))

	def test_sweep_ends_a_run_with_expired_proposals(self):
		run, names = self.waiting_run(1)
		frappe.db.set_value(common.ACTION, names[0], "expires_on", add_days(now_datetime(), -1))
		frappe.db.commit()
		scheduler.tick()
		self.assertEqual(self.status(run), "done")

	def test_other_user_sees_no_action(self):
		run, _names = self.waiting_run(1)
		with as_user(OTHER):
			self.assertEqual(frappe.get_list(common.ACTION, filters={"agent_run": run}), [])


class TestAgentWriteTool(AgentCase):
	scripted_tools = False

	def setUp(self):
		super().setUp()
		allow_records(self, "frappe")
		patch.object(model_loop.registry, "writes_enabled", autospec=True, return_value=True).start()
		with as_user(OWNER):
			todo = frappe.get_doc({"doctype": "ToDo", "description": "Invoice 7 is overdue"}).insert()
		self.todo = todo.name
		frappe.db.commit()

	def tearDown(self):
		frappe.db.rollback()
		frappe.db.delete(common.ACTION, {"owner": OWNER})
		frappe.db.delete("Comment", {"reference_doctype": "ToDo", "reference_name": self.todo})
		frappe.db.delete("ToDo", {"name": self.todo})
		super().tearDown()

	def test_write_call_is_a_proposal_until_the_owner_approves(self):
		args = {"doctype": "ToDo", "name": self.todo, "text": "Please send a reminder."}
		self.llm.turns = [tool_turn("add_comment", args), text_turn("Proposed one comment.")]
		run = self.start(self.make_agent(tools=["add_comment"]))
		comments = {"reference_doctype": "ToDo", "reference_name": self.todo, "comment_type": "Comment"}
		self.assertEqual(self.execute(run).status, "waiting_approval")
		self.assertEqual(frappe.db.count("Comment", comments), 0)
		with as_user(OWNER):
			(action,) = api.get_run(run)["actions"]
			service.approve(action["name"])
		self.assertEqual(frappe.db.count("Comment", comments), 1)
		self.assertEqual(frappe.db.get_value(common.RUN, run, "status"), "done")
