"""The background run and the scheduler, with a scripted model."""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.utils import add_to_date, now_datetime

from compass_ai import audit
from compass_ai.agents import cleanup, common, eligibility, scheduler
from compass_ai.api import agents as api
from compass_ai.constants import MAX_STEPS, ROLE_AGENT_BUILDER, ROLE_USER
from compass_ai.exceptions import BudgetExceeded, ProviderTimeout
from compass_ai.tests.agents_case import OWNER, AgentCase
from compass_ai.tests.helpers import as_user, make_user
from compass_ai.tests.llm_mock import text_turn, tool_turn


def enable_owner() -> None:
	# the tick commits, so the disabled state would outlive the test
	frappe.db.set_value("User", OWNER, "enabled", 1)
	frappe.db.commit()


class TestAgentRun(AgentCase):
	def test_runs_as_owner_with_its_tools_only(self):
		seen: list[tuple[str, str]] = []

		def call(name, raw, ctx):
			seen.append((frappe.session.user, ctx.agent_run))
			return self.registry_call.return_value

		self.registry_call.side_effect = call
		agent = self.make_agent()
		self.llm.turns = [tool_turn("get_record", {}), tool_turn("count_records", {}), text_turn("Done.")]
		run = self.start(agent)
		before = frappe.session.user
		doc = self.execute(run)
		self.assertEqual(frappe.session.user, before)
		self.assertEqual((doc.status, doc.result, doc.steps), ("done", "Done.", 3))
		self.assertEqual((doc.tokens_in, doc.tokens_out), (30, 15))
		self.assertEqual(seen, [(OWNER, run)])  # count_records is not in the list of this agent
		self.assertEqual([t["function"]["name"] for t in self.llm.calls[0][1].tools], ["get_record"])
		self.assertEqual(self.record.call_args.args[0], OWNER)

	def test_one_run_per_agent(self):
		agent = self.make_agent()
		self.start(agent)
		with as_user(OWNER):
			self.assertRaises(frappe.ValidationError, api.run_now, agent)

	def test_usage_limit(self):
		self.check_budget.side_effect = BudgetExceeded
		doc = self.execute(self.start(self.make_agent()))
		self.assertEqual((doc.status, doc.error), ("failed", "limit_reached"))
		self.assertEqual(self.llm.calls, [])

	def test_step_limit(self):
		self.llm.turns = [tool_turn("get_record", {}) for _i in range(MAX_STEPS + 3)]
		doc = self.execute(self.start(self.make_agent()))
		self.assertEqual((doc.status, doc.steps, len(self.llm.calls)), ("done", MAX_STEPS, MAX_STEPS))

	def test_provider_error(self):
		self.llm.turns = [ProviderTimeout()]
		doc = self.execute(self.start(self.make_agent()))
		self.assertEqual((doc.status, doc.error), ("failed", "timeout"))

	def test_role_lost_stops_the_agent(self):
		agent = self.make_agent(enabled=True)
		run = self.start(agent)
		make_user(OWNER, (ROLE_USER,))
		doc = self.execute(run)
		self.assertEqual((doc.status, doc.error), ("failed", "role_lost"))
		self.assertEqual(self.llm.calls, [])
		self.assertEqual(
			frappe.db.get_value(common.AGENT, agent, ["enabled", "stopped_reason"]), (0, "role_lost")
		)

	def test_role_lost_during_the_run(self):
		def call(name, raw, ctx):
			frappe.db.delete("Has Role", {"parent": OWNER, "role": ROLE_AGENT_BUILDER})
			frappe.db.commit()
			return self.registry_call.return_value

		self.registry_call.side_effect = call
		self.llm.turns = [tool_turn("get_record", {}), text_turn("no")]
		doc = self.execute(self.start(self.make_agent()))
		self.assertEqual((doc.status, doc.error, len(self.llm.calls)), ("failed", "role_lost", 1))


class TestAgentScheduler(AgentCase):
	def runs_of(self, agent: str) -> list[dict]:
		return frappe.get_all(common.RUN, filters={"agent": agent}, fields=["owner", "status"])

	def test_due_agent_is_queued_once_as_its_owner(self):
		agent = self.make_agent(enabled=True)
		scheduler.tick()
		scheduler.tick()
		self.assertEqual(self.runs_of(agent), [{"owner": OWNER, "status": "queued"}])
		self.assertGreater(frappe.db.get_value(common.AGENT, agent, "next_run_on"), now_datetime())
		self.assertEqual(self.enqueue.call_args.args[0], "compass_ai.agents.runner.run_agent")

	def test_switched_off_agent_is_not_queued(self):
		agent = self.make_agent()
		scheduler.tick()
		self.assertEqual(self.runs_of(agent), [])

	def test_disabled_owner_stops_the_agent(self):
		agent = self.make_agent(enabled=True)
		self.addCleanup(enable_owner)
		frappe.db.set_value("User", OWNER, "enabled", 0)
		scheduler.tick()
		self.assertEqual(self.runs_of(agent), [])
		self.assertEqual(
			frappe.db.get_value(common.AGENT, agent, "stopped_reason"), eligibility.OWNER_DISABLED
		)

	def dead_run(self, status: str = common.RUNNING) -> str:
		run = self.start(self.make_agent())
		old = add_to_date(now_datetime(), hours=-2)
		frappe.db.set_value(common.RUN, run, {"status": status, "modified": old}, update_modified=False)
		frappe.db.commit()
		return run

	def tick_with_change_after_the_list(self, run: str, values: dict) -> None:
		"""Another process changes the run after the sweep has listed it and before it writes."""
		real = frappe.get_all

		def listed(doctype, *args, **kwargs):
			rows = real(doctype, *args, **kwargs)
			if doctype == common.RUN and "modified" in kwargs.get("filters", {}):
				self.assertIn(run, rows)
				with self.secondary_connection():
					frappe.db.set_value(common.RUN, run, values)
					frappe.db.commit()
			return rows

		with patch.object(scheduler.frappe, "get_all", autospec=True, side_effect=listed):
			scheduler.tick()

	def test_dead_run_is_given_up(self):
		for status in (common.QUEUED, common.RUNNING):
			with self.subTest(status=status):
				run = self.dead_run(status)
				with patch.object(audit, "_dispatch", autospec=True) as dispatch:
					scheduler.tick()
				row = frappe.db.get_value(common.RUN, run, ["status", "error", "finished_on"], as_dict=True)
				self.assertEqual((row.status, row.error), ("failed", "interrupted"))
				self.assertIsNotNone(row.finished_on)
				sent = [c.args[0] for c in dispatch.call_args_list if c.args[0].entity_id == run]
				self.assertEqual([e.action for e in sent], [common.AGENT_RUN_FINISHED])
				self.assertEqual(sent[0].details, {"status": "failed", "error": "interrupted"})

	def test_run_that_finishes_during_the_sweep_keeps_its_result(self):
		run = self.dead_run()
		self.tick_with_change_after_the_list(run, {"status": "done", "result": "Report."})
		row = frappe.db.get_value(common.RUN, run, ["status", "error", "result"], as_dict=True)
		self.assertEqual((row.status, row.error or "", row.result), ("done", "", "Report."))

	def test_run_that_starts_during_the_sweep_goes_on(self):
		run = self.dead_run(common.QUEUED)
		self.tick_with_change_after_the_list(run, {"status": "running"})
		self.assertEqual(frappe.db.get_value(common.RUN, run, "status"), "running")


class TestAgentCleanup(AgentCase):
	def test_old_runs_are_purged_and_user_data_goes_with_the_user(self):
		agent = self.make_agent()
		run = self.start(agent)
		old = add_to_date(now_datetime(), days=-400)
		frappe.db.set_value(common.RUN, run, {"status": "done", "creation": old}, update_modified=False)
		settings = frappe._dict(enabled=1, retention_days=90)
		with patch.object(cleanup.frappe, "get_cached_doc", autospec=True, return_value=settings):
			cleanup.purge_runs()
		self.assertFalse(frappe.db.exists(common.RUN, run))
		cleanup.delete_user_data(frappe._dict(name=OWNER))
		self.assertFalse(frappe.db.exists(common.AGENT, agent))
		self.assertEqual(frappe.db.count("Compass Agent Tool", {"parent": agent}), 0)
