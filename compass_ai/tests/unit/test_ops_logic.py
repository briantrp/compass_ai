from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal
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
			patch.object(ops, "_configured_providers", return_value=[]),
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

	def test_error_totals_sum_the_period_and_split_today(self):
		rows = [
			{"date": date(2026, 1, 1), "provider": "p", "errors": Decimal(3)},
			{"date": date(2026, 1, 2), "provider": "p", "errors": Decimal(1)},
			{"date": date(2026, 1, 1), "provider": "q", "errors": None},
			{"date": date(2026, 1, 2), "provider": "", "errors": 9},
		]
		self.assertEqual(
			ops.error_totals(rows, "provider", "2026-01-02"),
			{"p": {"errors_today": 1, "errors_period": 4}, "q": {"errors_today": 0, "errors_period": 0}},
		)

	def test_provider_rows_tell_passed_failed_and_untested_apart(self):
		tested = "2026-01-01 10:00:00"
		configured = [
			{"name": "good", "kind": "chat", "last_test_ok": 1, "last_test_at": tested},
			{"name": "bad", "kind": "chat", "last_test_ok": 0, "last_test_at": tested},
			{"name": "new", "kind": "embedding", "last_test_ok": 0, "last_test_at": None},
		]
		rows = ops.provider_rows(configured, {"gone": {"errors_today": 0, "errors_period": 2}})
		self.assertEqual(
			[(r["provider"], r["last_test_ok"]) for r in rows],
			[("good", True), ("bad", False), ("new", None), ("gone", None)],
		)
		self.assertEqual(rows[0]["errors_period"], 0)
		self.assertEqual((rows[3]["kind"], rows[3]["errors_period"]), ("", 2))

	def test_clean_converts_types(self):
		row = ops._clean(
			{"date": "2026-01-01", "tokens_in": Decimal(5), "cost": Decimal("1.5"), "errors": None}
		)
		self.assertEqual(row["tokens_in"], 5)
		self.assertIsInstance(row["cost"], float)
		self.assertEqual(row["errors"], 0)
