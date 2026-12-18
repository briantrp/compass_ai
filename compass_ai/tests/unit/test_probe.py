from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.admin_service import build_app_items, embedding_signature, needs_reindex
from compass_ai.exceptions import (
	EgressBlocked,
	ProviderAuthError,
	ProviderBadResponse,
	ProviderContentFilter,
	ProviderContextLength,
	ProviderError,
	ProviderRateLimit,
	ProviderTimeout,
	ProviderUnreachable,
)
from compass_ai.llm.probe import classify, run_probe
from compass_ai.tests.llm_mock import FakeLLM, text_turn


class TestClassify(UnitTestCase):
	def test_table(self):
		cases = [
			(EgressBlocked("dns"), "dns"),
			(EgressBlocked("address"), "address_not_allowed"),
			(EgressBlocked("scheme"), "address_not_allowed"),
			(ProviderTimeout("x"), "timeout"),
			(ProviderAuthError("x"), "auth"),
			(ProviderUnreachable("x"), "dns"),
			(ProviderRateLimit("x"), "http_4xx"),
			(ProviderContextLength("x"), "http_4xx"),
			(ProviderContentFilter("x"), "http_4xx"),
			(ProviderBadResponse("http_5xx"), "http_5xx"),
			(ProviderBadResponse("http_4xx"), "http_4xx"),
			(ProviderBadResponse("too_large"), "too_large"),
			(ProviderBadResponse("something else"), "bad_response"),
			(ProviderError("x"), "bad_response"),
		]
		for exc, expected in cases:
			self.assertEqual(classify(exc), expected, type(exc).__name__)


class TestRunProbe(UnitTestCase):
	def test_chat_probe_sends_fixed_text(self):
		fake = FakeLLM([text_turn("pong")])
		ticks = iter([1.0, 1.25])
		result = run_probe(fake, "chat", clock=lambda: next(ticks))
		self.assertTrue(result.ok)
		self.assertEqual(result.latency_ms, 250)
		self.assertIsNone(result.dimension)
		messages, options = fake.calls[0]
		self.assertEqual(messages[0].content, "ping")
		self.assertEqual(options.max_tokens, 8)

	def test_embedding_probe_reports_dimension(self):
		result = run_probe(FakeLLM(embeddings=[[0.1, 0.2, 0.3]]), "embedding")
		self.assertEqual(result.dimension, 3)

	def test_embedding_probe_empty_vector_is_bad_response(self):
		with self.assertRaises(ProviderBadResponse):
			run_probe(FakeLLM(embeddings=[[]]), "embedding")

	def test_error_propagates(self):
		with self.assertRaises(ProviderAuthError):
			run_probe(FakeLLM([ProviderAuthError("x")]), "chat")


class TestPureHelpers(UnitTestCase):
	def test_app_items(self):
		items = build_app_items(
			["frappe", "compass_ai", "erpnext"], {"erpnext": True, "gone": True}, {"erpnext": "ERPNext"}
		)
		self.assertEqual([i.app for i in items], ["erpnext", "frappe", "gone"])
		self.assertTrue(items[0].rag_enabled)
		self.assertEqual(items[0].title, "ERPNext")
		self.assertFalse(items[2].installed)

	def test_app_items_capped(self):
		items = build_app_items([f"a{i:03}" for i in range(250)], {}, {})
		self.assertEqual(len(items), 200)

	def test_signature(self):
		sig = embedding_signature("p", "m", 8)
		self.assertEqual(sig, "p|m|8")
		self.assertTrue(needs_reindex("p|m|4", sig))
		self.assertFalse(needs_reindex("", sig))
		self.assertFalse(needs_reindex(sig, sig))
