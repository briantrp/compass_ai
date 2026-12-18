from __future__ import annotations

import unittest

from compass_ai.llm import wire
from compass_ai.types import ChatMessage, ChatOptions


class TestMergeSystem(unittest.TestCase):
	def test_consecutive_system_messages_are_joined(self) -> None:
		msgs = [
			ChatMessage(role="system", content="A"),
			ChatMessage(role="system", content="B"),
			ChatMessage(role="user", content="Q"),
		]
		payload = wire.build_chat_payload("m", msgs, ChatOptions(max_tokens=10, temperature=0))
		self.assertEqual([m["role"] for m in payload["messages"]], ["system", "user"])
		self.assertEqual(payload["messages"][0]["content"], "A\n\nB")
