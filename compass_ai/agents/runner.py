"""Background job of one agent run."""

from __future__ import annotations

import frappe

from compass_ai.agents import common, eligibility, model_loop, runs
from compass_ai.exceptions import BudgetExceeded, CompassError


def run_agent(run: str) -> None:
	row = frappe.db.get_value(common.RUN, run, ["owner", "agent", "status"], as_dict=True)
	if not row or row.status != common.QUEUED:
		return
	agent_owner = frappe.db.get_value(common.AGENT, row.agent, "owner")
	if agent_owner != row.owner:
		return  # the agent is gone, or the rows do not belong together
	with common.as_owner(row.owner):
		_execute(model_loop.RunState(run, row.agent, row.owner))


def _execute(state: model_loop.RunState) -> None:
	if not runs.claim(state.run):
		return
	frappe.set_user_lang(state.owner)
	# job code: the running state must be visible while the model works
	frappe.db.commit()
	error = ""
	try:
		reason = eligibility.stop_reason(state.owner)
		if reason:
			raise model_loop.AgentStopped(reason)
		agent = frappe.get_doc(common.AGENT, state.agent)
		agent.check_permission("read")
		model_loop.run(state, agent.instructions, [row.tool_name for row in agent.tools])
	except model_loop.AgentStopped as exc:
		frappe.db.rollback()
		eligibility.stop_agent(state.agent, exc.code)
		error = exc.code
	except BudgetExceeded:
		frappe.db.rollback()
		error = "limit_reached"
	except CompassError as exc:
		frappe.db.rollback()
		error = exc.code
	except Exception as exc:  # job boundary: nothing may escape as an unrecorded failure
		frappe.db.rollback()
		# class name only: the message could hold prompt or document text
		frappe.logger("compass_ai").error("agent run failed: %s %s", state.run, type(exc).__name__)
		error = "internal"
	runs.finish(
		state.run,
		error=error,
		result=state.text,
		counters=state.counters(),
		tool_log=state.tool_log,
		sources=state.sources,
	)
	# job code: the audit events are sent after the commit
	frappe.db.commit()
