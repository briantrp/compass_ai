"""The realtime event of a run, and the way from the scheduler tick through the queue to the result."""

from __future__ import annotations

from unittest.mock import create_autospec, patch

import frappe
from frappe.utils import add_days, add_to_date, now_datetime
from frappe.utils import background_jobs as jobs
from rq import Queue

from compass_ai.actions import service, store
from compass_ai.agents import common, events, runs, scheduler
from compass_ai.exceptions import ProviderTimeout
from compass_ai.tests.agents_case import OTHER, OWNER, AgentCase
from compass_ai.tests.helpers import as_user
from compass_ai.tests.llm_mock import text_turn

ROOM = f"user:{OWNER}"


class EventCase(AgentCase):
	def setUp(self):
		super().setUp()
		# below publish_realtime, so that the real room choice and the wait for the commit are tested
		self.emit = patch("frappe.realtime.emit_via_redis", autospec=True).start()

	def sent(self) -> list[tuple[dict, str]]:
		return [(c.args[1], c.args[2]) for c in self.emit.call_args_list if c.args[0] == events.EVENT]

	def statuses(self) -> list[str]:
		return [message["status"] for message, _room in self.sent()]

	def assert_owner_only(self) -> None:
		self.assertEqual({room for _message, room in self.sent()}, {ROOM})


class TestAgentRunEvents(EventCase):
	def test_every_status_goes_to_the_owner_only(self):
		agent = self.make_agent()
		self.llm.turns = [text_turn("secret of A")]
		run = self.start(agent)
		self.execute(run)
		self.assertEqual(
			[message for message, _room in self.sent()],
			[{"run": run, "agent": agent, "status": s, "error": ""} for s in ("queued", "running", "done")],
		)
		self.assert_owner_only()

	def test_failure_carries_the_code(self):
		self.llm.turns = [ProviderTimeout()]
		self.execute(self.start(self.make_agent()))
		message = self.sent()[-1][0]
		self.assertEqual((message["status"], message["error"]), ("failed", "timeout"))

	def test_nothing_is_sent_before_the_commit_or_after_a_rollback(self):
		agent = self.make_agent()
		with as_user(OWNER):
			runs.create_run(agent)
		self.assertEqual(self.sent(), [])
		frappe.db.rollback()
		frappe.db.commit()
		self.assertEqual(self.sent(), [])

	def test_a_task_id_does_not_redirect_the_event(self):
		agent = self.make_agent()
		with patch.object(frappe.local, "task_id", "chosen-by-caller"):
			self.start(agent)
		self.assertEqual(self.statuses(), ["queued"])
		self.assert_owner_only()

	def test_no_event_without_an_owner(self):
		run = self.start(self.make_agent())
		self.emit.reset_mock()
		frappe.db.set_value(common.RUN, run, "owner", "")
		events.publish_status(run, common.DONE)
		events.publish_status("no-such-run", common.DONE)
		frappe.db.set_value(common.RUN, run, "owner", OWNER)
		frappe.db.commit()
		self.assertEqual(self.sent(), [])

	def test_waiting_and_decided(self):
		self.addCleanup(self._drop_actions)
		run = self.start(self.make_agent())
		with as_user(OWNER), store.writing():
			action = frappe.get_doc(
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
		self.llm.turns = [text_turn("Proposed.")]
		self.execute(run)
		with as_user(OWNER):
			service.reject(action.name)
		frappe.db.commit()
		self.assertEqual(self.statuses(), ["queued", "running", "waiting_approval", "done"])
		self.assert_owner_only()

	def _drop_actions(self) -> None:
		frappe.db.delete(common.ACTION, {"owner": OWNER})
		frappe.db.commit()

	def test_run_given_up_by_the_sweep(self):
		run = self.start(self.make_agent())
		old = add_to_date(now_datetime(), hours=-2)
		frappe.db.set_value(common.RUN, run, {"status": "running", "modified": old}, update_modified=False)
		frappe.db.commit()
		scheduler.tick()
		message, room = self.sent()[-1]
		self.assertEqual(message["run"], run)
		self.assertEqual((message["status"], message["error"]), ("failed", "interrupted"))
		self.assertEqual(room, ROOM)


class TestTickToResult(EventCase):
	def setUp(self):
		super().setUp()
		# the real enqueue up to the Redis queue, which records the job instead of storing it
		self.enqueue.side_effect = jobs.enqueue
		self.queue = create_autospec(Queue, instance=True)
		self.queue.count = 0
		self.get_queue = patch.object(jobs, "get_queue", autospec=True, return_value=self.queue).start()
		patch.object(jobs, "get_job", autospec=True, return_value=None).start()

	def agent_jobs(self) -> list[dict]:
		found = [c.kwargs for c in self.queue.enqueue_call.call_args_list]
		return [j for j in found if j["kwargs"]["method"] == "compass_ai.agents.runner.run_agent"]

	def test_tick_is_registered(self):
		self.assertIn("compass_ai.agents.scheduler.tick", frappe.get_hooks("scheduler_events")["all"])

	def test_due_agent_is_enqueued_and_the_job_runs(self):
		due = self.make_agent(enabled=True)
		later = self.make_agent(user=OTHER, enabled=True)
		frappe.db.set_value(common.AGENT, due, "next_run_on", add_to_date(now_datetime(), minutes=-5))
		frappe.db.set_value(common.AGENT, later, "next_run_on", add_to_date(now_datetime(), hours=1))
		frappe.db.commit()

		scheduler.tick()
		(job,) = self.agent_jobs()
		run = frappe.db.get_value(common.RUN, {"agent": due}, "name")
		self.assertEqual(job["kwargs"]["kwargs"], {"run": run})
		self.assertEqual(job["kwargs"]["user"], OWNER)
		self.assertEqual(job["job_id"], jobs.create_job_id(f"compass_agent_run:{run}"))
		self.assertEqual(self.get_queue.call_args.args[0], "long")
		self.assertFalse(frappe.db.exists(common.RUN, {"agent": later}))
		self.assertEqual(self.llm.calls, [])  # the tick itself never asks the model

		scheduler.tick()
		self.assertEqual(len(self.agent_jobs()), 1)

		# what the worker does with the recorded job, in this process
		self.llm.turns = [text_turn("Report.")]
		jobs.execute_job(**{**job["kwargs"], "is_async": False})
		self.assertEqual(frappe.db.get_value(common.RUN, run, ["status", "result"]), ("done", "Report."))
		self.assertEqual(len(self.llm.calls), 1)
		self.assertEqual(self.statuses(), ["queued", "running", "done"])
		self.assert_owner_only()
