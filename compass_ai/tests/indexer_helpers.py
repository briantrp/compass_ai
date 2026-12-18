"""Shared setup for the RAG indexer tests: one fake app over the Fieldtest DocType, a fake embedder."""

from __future__ import annotations

from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.rag import sources, state, store
from compass_ai.tests.factories import PARENT, make_test_doctypes
from compass_ai.tests.llm_mock import FakeLLM

APP = "app_t"


class CountingLLM(FakeLLM):
	def __init__(self, *args, **kwargs) -> None:
		super().__init__(*args, **kwargs)
		self.embedded: list[str] = []

	def embed(self, texts):
		self.embedded += list(texts)
		return super().embed(texts)


class RagCase(IntegrationTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		make_test_doctypes()

	def setUp(self) -> None:
		super().setUp()
		if not store.vector_available(force=True):
			self.skipTest("VECTOR fehlt")
		store.recreate(2)
		frappe.db.delete(state.STATE_DOCTYPE)
		self.llm = CountingLLM()
		self.records: list[tuple] = []
		self.stack = ExitStack()
		enter = self.stack.enter_context
		enter(patch("compass_ai.rag.sources.indexed_doctypes", return_value={PARENT: APP}))
		enter(patch("compass_ai.rag.sources.attachments_enabled", return_value=False))
		enter(patch("compass_ai.providers.rag_apps", return_value=frozenset({APP})))
		enter(patch("compass_ai.rag.state.can_index", return_value=True))
		enter(patch("compass_ai.providers.client", return_value=SimpleNamespace(name="prov")))
		enter(patch("compass_ai.rag.indexer.connect", side_effect=lambda config: self.llm))
		enter(patch("compass_ai.usage.record", side_effect=lambda *a: self.records.append(a)))
		self.addCleanup(self.stack.close)
		self.addCleanup(frappe.db.sql_ddl, "DROP TABLE IF EXISTS compass_chunk")
		self.addCleanup(frappe.db.delete, state.STATE_DOCTYPE)
		self.addCleanup(sources.invalidate_indexed_doctypes)

	def make_doc(self, **values):
		doc = frappe.get_doc({"doctype": PARENT, "title": "Alpha title", **values})
		doc.insert(ignore_permissions=True)

		def drop() -> None:
			if frappe.db.exists(PARENT, doc.name):
				frappe.delete_doc(PARENT, doc.name, force=True, ignore_permissions=True)

		self.addCleanup(drop)
		return doc

	def chunk_text_of(self, doc) -> str:
		rows = frappe.db.sql("SELECT content FROM compass_chunk WHERE docname = %s", doc.name)
		return "\n".join(r[0] for r in rows)
