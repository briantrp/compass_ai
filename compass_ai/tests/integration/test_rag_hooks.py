from __future__ import annotations

import types
from unittest.mock import patch

import frappe

from compass_ai import hooks
from compass_ai.rag import indexer, state, store
from compass_ai.tests.factories import PARENT
from compass_ai.tests.indexer_helpers import APP, RagCase
from compass_ai.types import Chunk


def _settings(apps=(), blocks=()):
	rows = [types.SimpleNamespace(app=a, rag_enabled=on) for a, on in apps]
	pairs = [types.SimpleNamespace(document_type=d, fieldname=f) for d, f in blocks]
	return {"apps": rows, "field_blocks": pairs}


class _Doc(types.SimpleNamespace):
	def get(self, key, default=None):
		return getattr(self, key, default)


def _settings_doc(before, after):
	doc = _Doc(**after)
	doc.get_doc_before_save = lambda: _Doc(**before) if before is not None else None
	return doc


class TestRagHooks(RagCase):
	def test_hooks_py_registers_handler_and_scheduler(self):
		for event in ("after_insert", "on_update", "on_trash"):
			self.assertEqual(hooks.doc_events["*"][event], "compass_ai.rag.indexer.on_doc_update")
		self.assertIn("compass_ai.rag.indexer.reconcile", hooks.scheduler_events["hourly"])

	def test_handler_enqueues_one_deduplicated_job(self):
		doc = types.SimpleNamespace(doctype=PARENT, name="X-1")
		with patch("compass_ai.rag.indexer.frappe.enqueue") as enqueue:
			indexer.on_doc_update(doc)
		enqueue.assert_called_once()
		kw = enqueue.call_args.kwargs
		self.assertEqual(kw["job_id"], f"compass_idx:{PARENT}:X-1")
		self.assertTrue(kw["deduplicate"] and kw["enqueue_after_commit"])
		self.assertEqual(kw["queue"], "short")

	def test_handler_ignores_other_doctypes_migrate_and_swallows_errors(self):
		with patch("compass_ai.rag.indexer.frappe.enqueue") as enqueue:
			indexer.on_doc_update(types.SimpleNamespace(doctype="ToDo", name="1"))
			frappe.flags.in_migrate = True
			self.addCleanup(frappe.flags.pop, "in_migrate", None)
			indexer.on_doc_update(types.SimpleNamespace(doctype=PARENT, name="1"))
			frappe.flags.pop("in_migrate", None)
			enqueue.assert_not_called()
			enqueue.side_effect = RuntimeError("redis down")
			indexer.on_doc_update(types.SimpleNamespace(doctype=PARENT, name="1"))  # must not raise

	def test_comment_and_file_map_to_their_document(self):
		comment = _Doc(
			doctype="Comment",
			name="c1",
			comment_type="Comment",
			reference_doctype=PARENT,
			reference_name="D-1",
		)
		info = _Doc(
			doctype="Comment", name="c2", comment_type="Info", reference_doctype=PARENT, reference_name="D-1"
		)
		file = _Doc(doctype="File", name="f1", attached_to_doctype=PARENT, attached_to_name="D-1")
		self.assertEqual(indexer._target_of(comment), (PARENT, "D-1"))
		self.assertIsNone(indexer._target_of(info))
		self.assertIsNone(indexer._target_of(file))  # attachments off
		with patch("compass_ai.rag.sources.attachments_enabled", return_value=True):
			self.assertEqual(indexer._target_of(file), (PARENT, "D-1"))

	def test_settings_change_enqueues_one_job_per_change(self):
		before = _settings(apps=[("a", True), ("b", True)], blocks=[("T", "x")])
		after = _settings(apps=[("b", False), ("c", True)], blocks=[("T", "x"), ("T", "y")])
		with patch("compass_ai.rag.indexer.frappe.enqueue") as enqueue:
			indexer.on_settings_update(_settings_doc(before, after))
		calls = {(c.args[0].rsplit(".", 1)[1], c.kwargs["job_id"]) for c in enqueue.call_args_list}
		self.assertEqual(
			calls,
			{
				("reindex_app", "compass_reindex:c"),
				("purge_app", "compass_purge:a"),
				("purge_app", "compass_purge:b"),
				("purge_field", "compass_purge_field:T:y"),
			},
		)

	def test_no_change_no_job(self):
		same = _settings(apps=[("a", True)], blocks=[("T", "x")])
		with patch("compass_ai.rag.indexer.frappe.enqueue") as enqueue:
			indexer.on_settings_update(_settings_doc(same, same))
		enqueue.assert_not_called()

	def test_purge_app_removes_chunks_and_state_rows(self):
		store.insert([Chunk("e" * 40, APP, PARENT, "d", "title", "h" * 64, "x")], [[1, 0]])
		state.bump(APP, PARENT, pending=2)
		indexer.purge_app(APP)
		self.assertEqual(store.list_docs(None, 10), [])
		self.assertFalse(frappe.db.exists(state.STATE_DOCTYPE, f"{APP}|{PARENT}"))

	def test_purge_field_removes_plain_and_child_paths(self):
		rows = [
			Chunk("1" * 40, APP, PARENT, "d", "blocked_field", "h" * 64, "x"),
			Chunk("2" * 40, APP, PARENT, "d", "items.1.description", "h" * 64, "x"),
			Chunk("3" * 40, APP, PARENT, "d", "title", "h" * 64, "x"),
		]
		store.insert(rows, [[1, 0]] * 3)
		indexer.purge_field(PARENT, "blocked_field")
		indexer.purge_field("Fieldtest Item", "description")
		self.assertEqual(store.names_for_doc(PARENT, "d"), {"3" * 40})
