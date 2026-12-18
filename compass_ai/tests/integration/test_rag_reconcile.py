from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import patch

import frappe

from compass_ai.rag import housekeeping, indexer, state, store
from compass_ai.tests.factories import PARENT
from compass_ai.tests.indexer_helpers import APP, RagCase
from compass_ai.types import Chunk


def _orphan(name: str, doctype: str = PARENT, docname: str = "gone", app: str = APP) -> None:
	store.insert([Chunk(name, app, doctype, docname, "title", "h" * 64, "x")], [[1, 0]])


class TestRagReconcile(RagCase):
	def test_failure_of_one_document_does_not_stop_the_batch(self):
		a, b = self.make_doc(title="First"), self.make_doc(title="Second")
		real = indexer._index_one

		def flaky(app, doctype, name):
			if name == a.name:
				raise RuntimeError("boom")
			real(app, doctype, name)

		state.set_pending(APP, PARENT, 2)
		with patch("compass_ai.rag.indexer._index_one", side_effect=flaky):
			indexer.reindex_batch(APP, PARENT, "")
		row = frappe.db.get_value(
			state.STATE_DOCTYPE, f"{APP}|{PARENT}", ["failed", "pending", "last_error_kind"], as_dict=1
		)
		self.assertEqual((row.failed, row.last_error_kind), (1, "internal"))
		self.assertTrue(store.names_for_doc(PARENT, b.name) or store.names_for_doc(PARENT, a.name))

	def test_time_budget_continues_with_cursor_job_id(self):
		docs = [self.make_doc(title=f"Doc {i}") for i in range(2)]
		with (
			patch.object(indexer, "BATCH_TIME_BUDGET_S", -1),
			patch("compass_ai.rag.indexer.frappe.enqueue") as enqueue,
		):
			indexer.reindex_batch(APP, PARENT, "")
		enqueue.assert_called_once()
		kwargs = enqueue.call_args.kwargs
		first = sorted(d.name for d in docs)[0]
		self.assertEqual(kwargs["after"], first)
		self.assertTrue(kwargs["job_id"].endswith(f":{first}"))

	def test_batch_stops_when_app_is_off(self):
		doc = self.make_doc()
		with patch("compass_ai.providers.rag_apps", return_value=frozenset()):
			indexer.reindex_batch(APP, PARENT, "")
		self.assertEqual(store.names_for_doc(PARENT, doc.name), set())

	def test_reconcile_picks_up_changes_after_last_sync(self):
		doc = self.make_doc()
		state.bump(APP, PARENT, synced=datetime.now() - timedelta(days=1))
		indexer.reconcile()
		self.assertTrue(store.names_for_doc(PARENT, doc.name))

	def test_reconcile_skips_unsynced_doctype_and_removes_foreign_app_and_orphans(self):
		doc = self.make_doc()
		_orphan("a" * 40, docname="gone")
		_orphan("b" * 40, docname=doc.name, app="other_app")
		indexer.reconcile()
		self.assertEqual(store.list_docs(None, 10), [])  # orphan and foreign gone, nothing new indexed
		self.assertEqual(store.names_for_doc(PARENT, doc.name), set())

	def test_orphan_cursor_advances_and_clears(self):
		for i in range(3):
			_orphan(f"{i}" * 40, docname=f"gone-{i}")
		with patch.object(housekeeping, "RECONCILE_MAX_ORPHANS", 2):
			housekeeping.reconcile_orphans()
			cursor = frappe.cache.get_value(indexer.RECONCILE_CURSOR_KEY)
			self.assertEqual(cursor, [PARENT, "gone-1"])
			housekeeping.reconcile_orphans()
		self.assertIsNone(frappe.cache.get_value(indexer.RECONCILE_CURSOR_KEY))
		self.assertEqual(store.list_docs(None, 10), [])

	def test_orphan_of_removed_doctype_is_deleted(self):
		_orphan("c" * 40, doctype="No Such DocType")
		housekeeping.reconcile_orphans()
		self.assertEqual(store.list_docs(None, 10), [])

	def test_rebuild_resets_counters_and_plans_apps(self):
		_orphan("d" * 40)
		state.bump(APP, PARENT, failed=3)
		with (
			patch("compass_ai.rag.state.embedding_dimension", return_value=2),
			patch("compass_ai.rag.state.current_signature", return_value="p|m|2"),
			patch("compass_ai.rag.indexer.frappe.enqueue") as enqueue,
		):
			indexer.rebuild()
		self.assertEqual(store.list_docs(None, 10), [])
		self.assertEqual(frappe.db.get_single_value("Compass Settings", "index_signature"), "p|m|2")
		self.assertEqual(enqueue.call_count, 1)
		self.assertEqual(enqueue.call_args.kwargs["after"], "")
