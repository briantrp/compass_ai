from __future__ import annotations

import unittest

from compass_ai.providers import derive_state, host_port


def _state(**over):
	args = {
		"enabled": True,
		"chat_provider": "P",
		"chat_tested": True,
		"stored_rag": "off",
		"embedding_tested": True,
	}
	args.update(over)
	return derive_state(**args)


class TestHostPort(unittest.TestCase):
	def test_host_port_normalises_case_and_default_ports(self):
		self.assertEqual(host_port("https://API.Example.com/v1"), "api.example.com:443")
		self.assertEqual(host_port("http://h"), "h:80")
		self.assertEqual(host_port("https://h:8443"), "h:8443")
		self.assertEqual(host_port("not a url"), "")


class TestDeriveState(unittest.TestCase):
	def test_derive_state_covers_every_kind(self):
		self.assertEqual(_state(enabled=False).kind, "off_disabled")
		self.assertEqual(_state(chat_provider=None).kind, "off_no_provider")
		self.assertEqual(_state(chat_tested=False).kind, "off_untested")
		self.assertEqual(_state().kind, "active")

	def test_derive_state_rag_precedence(self):
		self.assertEqual(_state(enabled=False, stored_rag="unavailable").rag, "off_ai")
		self.assertEqual(_state(stored_rag="unavailable").rag, "off_no_vector")
		self.assertEqual(_state(stored_rag="needs_reindex").rag, "off_stale_index")
		self.assertEqual(_state(stored_rag="reindexing").rag, "on")  # old chunks stay searchable
		self.assertEqual(_state(stored_rag="ready").rag, "on")
		self.assertEqual(_state(embedding_tested=False).rag, "off_no_embedding")
		self.assertEqual(_state().rag, "off_no_app")
