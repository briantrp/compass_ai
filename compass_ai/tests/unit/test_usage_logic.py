from __future__ import annotations

import unittest
from datetime import datetime, timezone

from compass_ai.usage import compute_cost, estimate_tokens, next_midnight_iso, row_name


class TestUsageLogic(unittest.TestCase):
	def test_estimate_tokens_rounds_up_and_clamps(self):
		self.assertEqual(estimate_tokens(0), 0)
		self.assertEqual(estimate_tokens(1), 1)
		self.assertEqual(estimate_tokens(3), 1)
		self.assertEqual(estimate_tokens(4), 2)
		self.assertEqual(estimate_tokens(-5), 0)

	def test_compute_cost(self):
		self.assertAlmostEqual(compute_cost(1_000_000, 500_000, 2.0, 4.0), 4.0)
		self.assertEqual(compute_cost(-5, -5, 2.0, 4.0), 0.0)
		self.assertEqual(compute_cost(100, 100, 0, 0), 0.0)

	def test_row_name_is_stable_sha1(self):
		name = row_name("2026-12-18", "a@x.ch", "p", "")
		self.assertEqual(name, row_name("2026-12-18", "a@x.ch", "p", ""))
		self.assertEqual(len(name), 40)
		self.assertNotEqual(name, row_name("2026-12-18", "", "p", ""))

	def test_next_midnight_iso(self):
		now = datetime(2026, 12, 31, 14, 5, 9, tzinfo=timezone.utc)
		self.assertEqual(next_midnight_iso(now), "2027-01-01T00:00:00+00:00")
