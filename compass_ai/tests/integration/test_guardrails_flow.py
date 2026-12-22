"""The choke points: what is stored, shown and sent."""

from __future__ import annotations

import json
from unittest.mock import patch

import frappe
import httpx

from compass_ai.llm.client import LLMClient
from compass_ai.rag import indexer
from compass_ai.redaction_options import current_options
from compass_ai.tests.helpers import as_user
from compass_ai.tests.indexer_helpers import APP, RagCase
from compass_ai.tests.integration.test_chat_loop import U1, LoopCase
from compass_ai.tests.llm_mock import text_turn, tool_turn
from compass_ai.types import (
	ChatMessage,
	ChatOptions,
	ProviderConfig,
	RedactionOptions,
	StreamEvent,
	ToolResult,
)

IBAN = "CH9300762011623852957"
AHV = "756.9217.0769.85"
TOKEN = "ghp_" + "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4z1234"


class TestChatGuardrails(LoopCase):
	def test_question_is_stored_redacted_also_in_the_title(self):
		with as_user(U1):
			from compass_ai.chat import service

			turn = service.start_turn(
				U1, f"{AHV} {TOKEN}", conversation=None, context_doctype=None, context_name=None
			)
		stored = frappe.db.get_value("Compass Message", turn.user_message, "content")
		title = frappe.db.get_value("Compass Conversation", turn.conversation, "title")
		for text in (stored, title):
			self.assertNotIn("9217", text)
			self.assertNotIn("ghp_", text)
		self.assertEqual(turn.redacted, ("AHV number", "API key or token"))

	def test_tool_result_and_split_answer(self):
		answer = f"Pay to {IBAN} now."
		split = [StreamEvent("text", text=c) for c in answer] + text_turn("")[1:]
		self.llm.turns = [tool_turn("t", {"q": IBAN}), split]
		self.call_result = ToolResult(True, {"note": f"{AHV} and {TOKEN}"})
		doc = self.run_it()
		self.assertEqual(doc.content, "Pay to [redacted: IBAN] now.")
		sent = " ".join(m.content for m in self.llm.calls[-1][0])
		self.assertNotIn("9217", sent)
		self.assertNotIn("ghp_", sent)
		shown = json.dumps([e["message"] for e in self.events]) + doc.tool_calls
		self.assertNotIn(IBAN, shown)
		self.assertIn("redacted", [e["message"].get("code") for e in self.events])

	def test_history_from_before_the_feature_is_redacted(self):
		frappe.db.set_value("Compass Message", self.start.user_message, "content", f"is {TOKEN} valid?")
		self.run_it()
		self.assertNotIn("ghp_", self.llm.calls[0][0][-1].content)


class TestPayload(RagCase):
	def _client(self, seen: list[str], redaction: RedactionOptions) -> LLMClient:
		def handler(request: httpx.Request) -> httpx.Response:
			seen.append(request.content.decode())
			if request.url.path.endswith("/embeddings"):
				return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.0, 1.0]}]})
			return httpx.Response(200, content=b"data: [DONE]\n")

		config = ProviderConfig("p", "https://p.example/v1", "m", "chat", "", redaction=redaction)
		http = httpx.Client(transport=httpx.MockTransport(handler), base_url="https://p.example")
		return LLMClient(config, http)

	def test_every_request_body_is_redacted(self):
		seen: list[str] = []
		client = self._client(seen, RedactionOptions())
		schema = {"type": "function", "function": {"name": "t", "description": f"use {TOKEN}"}}
		messages = [ChatMessage("system", AHV), ChatMessage("user", IBAN)]
		list(client.chat_stream(messages, ChatOptions(10, 0, tools=(schema,))))
		client.embed([f"{AHV} {IBAN} {TOKEN}"])
		for body in seen:
			for secret in ("9217", IBAN, "ghp_"):
				self.assertNotIn(secret, body)

	def test_index_text_is_redacted_before_chunking(self):
		doc = self.make_doc()
		# one value longer than a chunk: cut first, its second half would pass for harmless text
		long_text = f"Konto {IBAN} " + "x " * 700 + f"password: {'z9' * 900}"
		with patch.object(indexer, "indexable_texts", return_value=[("title", long_text)]):
			wanted = indexer._wanted_chunks(APP, doc)
		text = " ".join(c.content for c in wanted.values())
		self.assertNotIn(IBAN, text)
		self.assertNotIn("z9z9", text)

	def test_switches_from_settings(self):
		self.assertEqual(current_options(), RedactionOptions())
		settings = frappe.get_cached_doc("Compass Settings")
		with patch.dict(settings.__dict__, {"redact_ibans": 0}):
			self.assertEqual(current_options(), RedactionOptions(ibans=False))
