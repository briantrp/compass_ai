from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

import compass_ai.providers as providers
from compass_ai.rag import state
from compass_ai.rag.state import STATE_DOCTYPE, RagFacts


def _row(app: str, dt: str) -> dict:
	return frappe.db.get_value(
		STATE_DOCTYPE, f"{app}|{dt}", ["pending", "failed", "last_synced_at", "last_error_kind"], as_dict=True
	)


class TestRagState(IntegrationTestCase):
	def setUp(self) -> None:
		frappe.db.delete(STATE_DOCTYPE)

	def tearDown(self) -> None:
		frappe.db.delete(STATE_DOCTYPE)

	def test_bump_creates_row_adds_deltas_and_floors_at_zero(self):
		state.bump("a", "Note", pending=3)
		state.bump("a", "Note", pending=-1, failed=2, error_kind="timeout")
		row = _row("a", "Note")
		self.assertEqual((row.pending, row.failed, row.last_error_kind), (2, 2, "timeout"))
		state.bump("a", "Note", pending=-50)
		self.assertEqual(_row("a", "Note").pending, 0)

	def test_bump_first_call_with_negative_delta_starts_at_zero(self):
		state.bump("a", "Task", pending=-4)
		self.assertEqual(_row("a", "Task").pending, 0)

	def test_synced_only_moves_forward_and_empty_error_keeps_old(self):
		late = datetime(2026, 1, 2, 10, 0, 0)
		state.bump("a", "Note", synced=late, error_kind="auth")
		state.bump("a", "Note", synced=late - timedelta(days=1))
		state.bump("a", "Note")
		row = _row("a", "Note")
		self.assertEqual(row.last_synced_at, late)
		self.assertEqual(row.last_error_kind, "auth")

	def test_set_pending_is_absolute(self):
		state.bump("a", "Note", pending=9)
		state.set_pending("a", "Note", 4)
		self.assertEqual(_row("a", "Note").pending, 4)

	def test_delete_app_rows_only_removes_that_app(self):
		state.bump("a", "Note", pending=1)
		state.bump("b", "Note", pending=1)
		state.delete_app_rows("a")
		self.assertIsNone(_row("a", "Note"))
		self.assertIsNotNone(_row("b", "Note"))

	def test_refresh_writes_only_on_change(self):
		with patch.object(state, "gather_facts", return_value=RagFacts(True, True, 1, "", "p|m|4", 0)):
			frappe.db.set_single_value("Compass Settings", "rag_state", "off", update_modified=False)
			self.assertEqual(state.refresh_rag_state(), "ready")
			with patch("compass_ai.rag.state.frappe.db.set_single_value") as write:
				self.assertEqual(state.refresh_rag_state(), "ready")
				write.assert_not_called()

	def test_on_migrate_without_vector_sets_unavailable(self):
		with patch("compass_ai.rag.state.store.vector_available", return_value=False):
			state.on_migrate()
		self.assertEqual(frappe.db.get_single_value("Compass Settings", "vector_available"), 0)
		self.assertEqual(frappe.db.get_single_value("Compass Settings", "rag_state"), "unavailable")

	def test_current_signature_empty_without_provider(self):
		with patch.object(state, "_embedding_provider", return_value=None):
			self.assertEqual(state.current_signature(), "")
			self.assertIsNone(state.embedding_dimension())

	def test_current_signature_joins_provider_model_dimension(self):
		row = frappe._dict(name="emb", model="m1", embedding_dimension=8)
		with patch.object(state, "_embedding_provider", return_value=row):
			self.assertEqual(state.current_signature(), "emb|m1|8")
			self.assertEqual(state.embedding_dimension(), 8)

	def test_adopt_signature_if_empty_never_overwrites(self):
		frappe.db.set_single_value("Compass Settings", "index_signature", "", update_modified=False)
		with patch.object(state, "current_signature", return_value="x|y|2"):
			state.adopt_signature_if_empty()
			self.assertEqual(frappe.db.get_single_value("Compass Settings", "index_signature"), "x|y|2")
		with patch.object(state, "current_signature", return_value="z|z|9"):
			state.adopt_signature_if_empty()
			self.assertEqual(frappe.db.get_single_value("Compass Settings", "index_signature"), "x|y|2")
		frappe.db.set_single_value("Compass Settings", "index_signature", "", update_modified=False)

	def test_rag_apps_only_rows_with_rag_enabled(self):
		rows = [frappe._dict(app="a", rag_enabled=1), frappe._dict(app="b", rag_enabled=0)]
		settings = SimpleNamespace(get=lambda key, default=None: rows)
		with patch.object(providers.frappe, "get_cached_doc", return_value=settings):
			self.assertEqual(providers.rag_apps(), frozenset({"a"}))
