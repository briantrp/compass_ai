from __future__ import annotations

from unittest.mock import patch

from frappe.tests import UnitTestCase

from compass_ai.rag import store
from compass_ai.types import Chunk


class TestRagStoreUnit(UnitTestCase):
	def test_vector_literal_formats_floats(self):
		self.assertEqual(store.vector_literal([1, 0.5, -2]), "[1.0,0.5,-2.0]")

	def test_vector_literal_rejects_empty_and_non_finite(self):
		for bad in ([], [float("nan")], [1.0, float("inf")]):
			with self.assertRaises(ValueError):
				store.vector_literal(bad)

	def test_dimension_accepts_range_and_rejects_hostile_values(self):
		self.assertEqual(store._dimension(4), 4)
		self.assertEqual(store._dimension(store.MAX_DIMENSION), store.MAX_DIMENSION)
		for bad in ("4); DROP", True, 0, 10**6, -1, 4.0, None):
			with self.assertRaises(ValueError, msg=repr(bad)):
				store._dimension(bad)

	def test_hostile_dimension_runs_no_sql(self):
		with patch("compass_ai.rag.store.frappe.db.sql_ddl") as ddl:
			for fn in (store.ensure_table, store.recreate):
				with self.assertRaises(ValueError):
					fn("4); DROP TABLE x")
			ddl.assert_not_called()

	def test_search_without_apps_returns_empty_and_runs_no_sql(self):
		with patch("compass_ai.rag.store.frappe.db.sql") as sql:
			self.assertEqual(store.search([1.0], apps=[], doctype=None, limit=5), [])
			sql.assert_not_called()

	def test_insert_rejects_unequal_lengths_and_empty_vectors(self):
		chunk = Chunk("n", "a", "D", "d", "f", "h", "c")
		with patch("compass_ai.rag.store.frappe.db.sql") as sql:
			with self.assertRaises(ValueError):
				store.insert([chunk], [])
			with self.assertRaises(ValueError):
				store.insert([chunk], [[]])
			sql.assert_not_called()

	def test_score_is_clamped(self):
		self.assertEqual(store._score(-0.5), 1.0)
		self.assertEqual(store._score(3), 0.0)
		self.assertAlmostEqual(store._score(0.25), 0.75)
