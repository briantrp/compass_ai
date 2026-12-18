from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.exceptions import RagStoreError
from compass_ai.rag import store
from compass_ai.types import Chunk


def _chunk(name: str, app: str = "app_a", doctype: str = "Note", docname: str = "N-1", field: str = "body"):
	return Chunk(name, app, doctype, docname, field, "h" * 64, f"text {name}")


class TestRagStore(IntegrationTestCase):
	def setUp(self) -> None:
		if not store.vector_available(force=True):
			self.skipTest("VECTOR fehlt: MariaDB ohne VEC_* Funktionen")
		store.recreate(4)

	def tearDown(self) -> None:
		frappe.db.sql_ddl("DROP TABLE IF EXISTS compass_chunk")

	def test_roundtrip_insert_search_delete(self):
		store.insert([_chunk("a"), _chunk("b", docname="N-2")], [[1, 0, 0, 0], [0, 1, 0, 0]])
		hits = store.search([1, 0.1, 0, 0], apps=["app_a"], doctype=None, limit=5)
		self.assertEqual([h.chunk.name for h in hits], ["a", "b"])
		self.assertGreater(hits[0].score, hits[1].score)
		self.assertTrue(0 <= hits[1].score <= 1)
		self.assertEqual(store.names_for_doc("Note", "N-1"), {"a"})
		store.delete_doc("Note", "N-1")
		self.assertEqual(store.names_for_doc("Note", "N-1"), set())
		self.assertEqual(store.delete_app("app_a"), 1)
		self.assertEqual(store.list_docs(None, 10), [])

	def test_search_filters_by_app_and_doctype(self):
		store.insert(
			[_chunk("a"), _chunk("b", app="app_b"), _chunk("c", doctype="Task")],
			[[1, 0, 0, 0]] * 3,
		)
		by_app = store.search([1, 0, 0, 0], apps=["app_b"], doctype=None, limit=5)
		self.assertEqual([h.chunk.name for h in by_app], ["b"])
		by_dt = store.search([1, 0, 0, 0], apps=["app_a"], doctype="Task", limit=5)
		self.assertEqual([h.chunk.name for h in by_dt], ["c"])

	def test_insert_same_name_updates_instead_of_failing(self):
		store.insert([_chunk("a")], [[1, 0, 0, 0]])
		store.insert([_chunk("a")], [[0, 1, 0, 0]])
		hits = store.search([0, 1, 0, 0], apps=["app_a"], doctype=None, limit=5)
		self.assertEqual(len(hits), 1)
		self.assertGreater(hits[0].score, 0.99)

	def test_hostile_docname_deletes_only_that_document(self):
		evil = "x' OR '1'='1 %s %(a)s"
		store.insert([_chunk("a", docname=evil), _chunk("b", docname="safe")], [[1, 0, 0, 0]] * 2)
		store.delete_doc("Note", evil)
		self.assertEqual(store.names_for_doc("Note", "safe"), {"b"})
		self.assertEqual(store.names_for_doc("Note", evil), set())

	def test_delete_field_escapes_like_wildcards(self):
		store.insert(
			[
				_chunk("a", field="item_name"),
				_chunk("b", field="itemXname"),
				_chunk("c", field="rows.item_name"),
			],
			[[1, 0, 0, 0]] * 3,
		)
		self.assertEqual(store.delete_field("Note", "item_name"), 2)
		self.assertEqual(store.names_for_doc("Note", "N-1"), {"b"})

	def test_delete_apps_not_in_and_batching(self):
		store.insert([_chunk(f"c{i}", app="gone") for i in range(3)] + [_chunk("k")], [[1, 0, 0, 0]] * 4)
		self.assertEqual(store.delete_apps_not_in(["app_a"], batch=2), 2)
		self.assertEqual(store.delete_apps_not_in(["app_a"], batch=2), 1)
		self.assertEqual(store.delete_apps_not_in(["app_a"], batch=2), 0)
		self.assertEqual(store.names_for_doc("Note", "N-1"), {"k"})

	def test_list_docs_keyset_pages(self):
		store.insert(
			[_chunk("a", docname="A"), _chunk("b", docname="B"), _chunk("c", docname="C")], [[1, 0, 0, 0]] * 3
		)
		first = store.list_docs(None, 2)
		self.assertEqual(first, [("Note", "A"), ("Note", "B")])
		self.assertEqual(store.list_docs(first[-1], 2), [("Note", "C")])

	def test_wrong_dimension_raises_store_error_without_mysql_text(self):
		with self.assertRaises(RagStoreError) as ctx:
			store.insert([_chunk("a")], [[1, 0]])
		self.assertEqual(str(ctx.exception), "rag_store")

	def test_vector_available_is_cached_and_force_refreshes(self):
		frappe.cache.delete_value(store.VECTOR_OK_KEY)
		self.assertTrue(store.vector_available())
		frappe.cache.set_value(store.VECTOR_OK_KEY, 0)
		self.assertFalse(store.vector_available())
		self.assertTrue(store.vector_available(force=True))
