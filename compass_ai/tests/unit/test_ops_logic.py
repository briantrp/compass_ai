from __future__ import annotations

import unittest
from unittest.mock import patch

from compass_ai import ops


class TestOpsLogic(unittest.TestCase):
	def test_clamp(self):
		self.assertEqual(ops.clamp(0, 1, 90), 1)
		self.assertEqual(ops.clamp(1000, 1, 90), 90)
		self.assertEqual(ops.clamp(10000, 1, 200), 200)
		self.assertEqual(ops.clamp(14, 1, 90), 14)

	def test_overview_clamps_arguments(self):
		with (
			patch.object(ops, "_index_page", return_value=([], False)) as page,
			patch.object(ops, "_grouped", return_value=[]),
			patch.object(ops.frappe.db, "get_single_value", return_value="ready"),
			patch.object(ops.state, "current_signature", return_value="a|b|3"),
		):
			result = ops.overview(1000, -5, 10000)
		page.assert_called_once_with(0, 200)
		self.assertEqual(result["signature"], "a|b|3")
		self.assertEqual(result["rag_state"], "ready")
		self.assertEqual(
			set(result), {"usage", "providers", "tools", "index", "index_has_more", "rag_state", "signature"}
		)

	def test_clean_converts_types(self):
		from decimal import Decimal

		row = ops._clean(
			{"date": "2026-01-01", "tokens_in": Decimal(5), "cost": Decimal("1.5"), "errors": None}
		)
		self.assertEqual(row["tokens_in"], 5)
		self.assertIsInstance(row["cost"], float)
		self.assertEqual(row["errors"], 0)
