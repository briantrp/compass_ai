from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import nowdate

from compass_ai import usage
from compass_ai.exceptions import BudgetExceeded

U1, U2 = "usage-a@example.com", "usage-b@example.com"


def _rows(**filters) -> list[dict]:
	return frappe.get_all(
		"Compass Usage Day",
		filters={"date": nowdate(), **filters},
		fields=["tokens_in", "tokens_out", "errors", "provider", "tool", "user"],
	)


class TestUsage(IntegrationTestCase):
	def setUp(self):
		frappe.db.delete("Compass Usage Day")
		frappe.db.set_single_value("Compass Settings", "daily_token_limit", 0)

	def test_record_upserts_atomically_into_user_and_sum_rows(self):
		usage.record(U1, "prov", 10, 5)
		usage.record(U1, "prov", 10, 5)
		usage.record(U2, "prov", 1, 1)
		user_row = _rows(user=U1)
		self.assertEqual(len(user_row), 1)
		self.assertEqual((user_row[0].tokens_in, user_row[0].tokens_out), (20, 10))
		self.assertEqual(len(_rows(user=U2)), 1)
		total = _rows(user="")
		self.assertEqual(len(total), 1)
		self.assertEqual(total[0].tokens_in, 21)

	def test_empty_user_writes_only_sum_row_and_negative_is_clamped(self):
		usage.record("", "prov", -5, 7)
		rows = _rows()
		self.assertEqual(len(rows), 1)
		self.assertEqual((rows[0].user, rows[0].tokens_in, rows[0].tokens_out), ("", 0, 7))

	def test_budget_sums_over_calls_and_zero_is_unlimited(self):
		usage.record(U1, "prov", 60, 0)  # two conversations or tabs are the same user
		usage.record(U1, "prov", 50, 0)
		usage.check_budget(U1)  # limit 0
		self.assertIsNone(usage.daily_limit(U1))
		frappe.db.set_single_value("Compass Settings", "daily_token_limit", 100)
		with self.assertRaises(BudgetExceeded):
			usage.check_budget(U1)
		usage.check_budget(U2)
		frappe.db.set_single_value("Compass Settings", "daily_token_limit", 1000)
		usage.check_budget(U1)  # change applies at once
		limit = usage.daily_limit(U1)
		self.assertEqual((limit.used, limit.max), (110, 1000))
		self.assertIn("T00:00:00", limit.resets_at)

	def test_errors_by_provider_and_by_tool_use_separate_columns(self):
		usage.count_error("prov")
		usage.count_error("prov")
		usage.count_tool_error("search")
		by_provider = _rows(provider="prov")
		self.assertEqual((len(by_provider), by_provider[0].errors, by_provider[0].tool), (1, 2, ""))
		by_tool = _rows(tool="search")
		self.assertEqual((len(by_tool), by_tool[0].errors, by_tool[0].provider), (1, 1, ""))
