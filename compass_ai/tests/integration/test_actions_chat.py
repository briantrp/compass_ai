"""A write call in a chat turn: the model is told that it waits, the UI gets the proposal."""

from __future__ import annotations

from compass_ai.chat.prompt_text import PROPOSAL_WAITS
from compass_ai.tests.integration.test_chat_loop import U1, LoopCase
from compass_ai.tests.llm_mock import text_turn, tool_turn
from compass_ai.types import ToolResult


class TestActionInTurn(LoopCase):
	def test_event_tool_log_and_model_reply(self):
		action = {"name": "a1", "status": "pending"}
		self.registry_call.side_effect = None
		self.registry_call.return_value = ToolResult(True, {"status": "waiting_approval"}, action="a1")
		from unittest.mock import patch

		from compass_ai.chat import loop

		self.llm.turns = [tool_turn("add_comment", {}), text_turn("It waits for approval.")]
		with (
			patch.object(loop.action_store, "get_own", autospec=True),
			patch.object(loop.action_store, "present", autospec=True, return_value=action),
		):
			msg = self.run_it()
		event = next(e for e in self.events if e["message"]["type"] == "action")
		self.assertEqual((event["user"], event["message"]["action"]), (U1, action))
		self.assertEqual(event["message"]["call_id"], "call_1")
		self.assertIn('"action": "a1"', msg.tool_calls)
		self.assertEqual(self.llm.calls[1][0][-1].content, PROPOSAL_WAITS)
