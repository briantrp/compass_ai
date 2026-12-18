from __future__ import annotations

import frappe

from compass_ai.constants import EMBED_BATCH
from compass_ai.exceptions import ProviderError
from compass_ai.rag import indexer, state, store
from compass_ai.tests.factories import PARENT
from compass_ai.tests.indexer_helpers import APP, RagCase


class TestRagIndexer(RagCase):
	def test_password_and_permlevel_fields_never_enter_the_index(self):
		doc = self.make_doc(api_secret="hunter2-pass", secret_note="level one text", blocked_field="ok")
		indexer.index_document(PARENT, doc.name)
		text = self.chunk_text_of(doc)
		self.assertIn("Alpha title", text)
		self.assertNotIn("hunter2", text)
		self.assertNotIn("level one text", text)

	def test_blocked_field_is_missing(self):
		doc = self.make_doc(blocked_field="blocked words")
		from unittest.mock import patch

		with patch("compass_ai.field_access.blocks", return_value=frozenset({(PARENT, "blocked_field")})):
			indexer.index_document(PARENT, doc.name)
		self.assertNotIn("blocked words", self.chunk_text_of(doc))

	def test_deleted_document_removes_its_chunks(self):
		doc = self.make_doc()
		indexer.index_document(PARENT, doc.name)
		self.assertTrue(store.names_for_doc(PARENT, doc.name))
		frappe.delete_doc(PARENT, doc.name, force=True, ignore_permissions=True)
		indexer.index_document(PARENT, doc.name)
		self.assertEqual(store.names_for_doc(PARENT, doc.name), set())

	def test_second_run_embeds_nothing_and_change_embeds_only_new_chunk(self):
		doc = self.make_doc(items=[{"description": "row text"}])
		indexer.index_document(PARENT, doc.name)
		first = len(self.llm.embedded)
		self.assertEqual(first, 2)
		self.assertIn(f"{PARENT} / Title\n", self.llm.embedded[0])
		indexer.index_document(PARENT, doc.name)
		self.assertEqual(len(self.llm.embedded), first)
		doc.reload()
		doc.title = "Changed title"
		doc.save(ignore_permissions=True)
		indexer.index_document(PARENT, doc.name)
		self.assertEqual(len(self.llm.embedded), first + 1)
		self.assertIn("Changed title", self.chunk_text_of(doc))
		self.assertNotIn("Alpha title", self.chunk_text_of(doc))

	def test_usage_recorded_per_embedding_batch(self):
		doc = self.make_doc()
		indexer.index_document(PARENT, doc.name)
		self.assertEqual(len(self.records), 1)
		user, provider, tokens_in, tokens_out = self.records[0]
		self.assertEqual((user, provider, tokens_out), ("", "prov", 0))
		self.assertGreater(tokens_in, 0)

	def test_vector_count_mismatch_counts_as_bad_response(self):
		doc = self.make_doc()
		self.llm.embeddings = []  # provider returns no vectors
		indexer.index_document(PARENT, doc.name)
		row = frappe.db.get_value(
			state.STATE_DOCTYPE, f"{APP}|{PARENT}", ["failed", "last_error_kind"], as_dict=1
		)
		self.assertEqual((row.failed, row.last_error_kind), (1, "bad_response"))
		self.assertEqual(store.names_for_doc(PARENT, doc.name), set())

	def test_provider_error_kind_is_stored(self):
		doc = self.make_doc()

		def boom(texts):
			raise ProviderError("x", kind="timeout")

		self.llm.embed = boom
		indexer.index_document(PARENT, doc.name)
		kind = frappe.db.get_value(state.STATE_DOCTYPE, f"{APP}|{PARENT}", "last_error_kind")
		self.assertEqual(kind, "timeout")

	def test_embed_batches_keep_order_and_count(self):
		chunks = [
			indexer.Chunk(f"{i:040d}", APP, PARENT, "d", "title", "h" * 64, f"t{i}")
			for i in range(EMBED_BATCH + 3)
		]
		vectors = indexer._embed(PARENT, chunks)
		self.assertEqual(len(vectors), len(chunks))
		self.assertEqual(len(self.records), 2)

	def test_disabled_app_is_not_indexed(self):
		from unittest.mock import patch

		doc = self.make_doc()
		with patch("compass_ai.providers.rag_apps", return_value=frozenset()):
			indexer.index_document(PARENT, doc.name)
		self.assertEqual(store.names_for_doc(PARENT, doc.name), set())
