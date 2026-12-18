from __future__ import annotations

from dataclasses import replace

from frappe.tests import UnitTestCase

from compass_ai.rag.state import RagFacts, derive_rag_state

READY = RagFacts(True, True, 1, "p|m|4", "p|m|4", 0)


class TestDeriveRagState(UnitTestCase):
	def test_all_five_states(self):
		self.assertEqual(derive_rag_state(replace(READY, vector_available=False)), "unavailable")
		self.assertEqual(derive_rag_state(replace(READY, embedding_ok=False)), "off")
		self.assertEqual(derive_rag_state(replace(READY, current_signature="p|m|8")), "needs_reindex")
		self.assertEqual(derive_rag_state(replace(READY, pending=3)), "reindexing")
		self.assertEqual(derive_rag_state(READY), "ready")

	def test_no_enabled_app_is_off(self):
		self.assertEqual(derive_rag_state(replace(READY, apps_enabled=0)), "off")

	def test_precedence_unavailable_beats_everything(self):
		facts = RagFacts(False, False, 0, "a", "b", 5)
		self.assertEqual(derive_rag_state(facts), "unavailable")

	def test_precedence_off_beats_needs_reindex_and_reindexing(self):
		facts = RagFacts(True, False, 1, "a", "b", 5)
		self.assertEqual(derive_rag_state(facts), "off")

	def test_needs_reindex_beats_reindexing(self):
		facts = RagFacts(True, True, 1, "a", "b", 5)
		self.assertEqual(derive_rag_state(facts), "needs_reindex")

	def test_empty_stored_signature_never_needs_reindex(self):
		self.assertEqual(derive_rag_state(replace(READY, stored_signature="")), "ready")
