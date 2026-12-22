"""Shared set-up of the agent tests: two builders, one plain user, a scripted model."""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.agents import common, model_loop, runner
from compass_ai.api import agents as api
from compass_ai.constants import ROLE_AGENT_BUILDER, ROLE_USER
from compass_ai.tests.helpers import as_user, make_user
from compass_ai.tests.llm_mock import FakeLLM
from compass_ai.types import AIState, ProviderConfig, ToolResult, ToolSpec

OWNER = "agent-owner@example.com"
OTHER = "agent-other@example.com"
PLAIN = "agent-plain@example.com"
USERS = (OWNER, OTHER, PLAIN)


def spec(name: str) -> ToolSpec:
	return ToolSpec(name, "d", {"type": "object", "properties": {}}, "x", True, "compass", "compass")


class AgentCase(IntegrationTestCase):
	scripted_tools = True  # False: the real registry, for tests of a real write tool

	def setUp(self):
		frappe.db.rollback()
		make_user(OWNER, (ROLE_USER, ROLE_AGENT_BUILDER))
		make_user(OTHER, (ROLE_USER, ROLE_AGENT_BUILDER))
		make_user(PLAIN, (ROLE_USER,))
		frappe.db.set_value("User", OWNER, "enabled", 1)
		self._wipe()
		self.llm = FakeLLM()
		ai = AIState("active", "off_ai")
		config = ProviderConfig("p", "https://x.invalid", "m", "chat", "k")
		catalog = {name: spec(name) for name in ("get_record", "count_records")}
		self.used = 0
		self.addCleanup(patch.stopall)
		if self.scripted_tools:
			patch.object(model_loop.registry, "catalog", autospec=True, return_value=catalog).start()
			patch.object(
				model_loop.registry, "offered", autospec=True, return_value=tuple(catalog.values())
			).start()
			result = ToolResult(True, {"n": 1})
			self.registry_call = patch.object(
				model_loop.registry, "call", autospec=True, return_value=result
			).start()
		patch.object(model_loop.providers, "ai_state", autospec=True, return_value=ai).start()
		patch.object(model_loop.providers, "client", autospec=True, return_value=config).start()
		patch.object(model_loop, "connect", autospec=True, return_value=self.llm).start()
		patch.object(model_loop.extensions, "prompt_contributions", autospec=True, return_value=()).start()
		self.check_budget = patch.object(model_loop.usage, "check_budget", autospec=True).start()
		self.record = patch.object(model_loop.usage, "record", autospec=True).start()
		patch.object(model_loop.usage, "count_error", autospec=True).start()
		self.enqueue = patch("frappe.enqueue", autospec=True).start()

	def tearDown(self):
		frappe.db.rollback()
		self._wipe()

	def _wipe(self) -> None:
		for user in USERS:
			for doctype in (common.RUN, common.AGENT):
				frappe.db.delete(doctype, {"owner": user})
		frappe.db.commit()

	def make_agent(self, user: str = OWNER, **values) -> str:
		data = {"title": "A", "instructions": "Count.", "tools": ["get_record"], "schedule": "daily"}
		with as_user(user):
			name = api.save(**{**data, **values})["name"]
		frappe.db.commit()
		return name

	def start(self, agent: str, user: str = OWNER) -> str:
		with as_user(user):
			run = api.run_now(agent)["run"]
		frappe.db.commit()
		return run

	def execute(self, run: str):
		"""As the queue does it: the job starts as someone else than the owner."""
		runner.run_agent(run)
		return frappe.get_doc(common.RUN, run)
