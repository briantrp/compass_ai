from __future__ import annotations

from unittest.mock import patch

from compass_ai.tests.more_tools_case import ORDER, MoreToolsCase, run
from compass_ai.tests.tool_fixtures import USER_A, USER_B, USER_C


def agg(user: str, **args):
	return run(user, "aggregate_records", {"doctype": ORDER, **args})


def lines(result) -> list[list[str]]:
	return [row.split(" | ") for row in result.data["rows"].splitlines()[1:]]


class TestAggregateRecords(MoreToolsCase):
	def test_count_respects_user_permissions(self):
		self.assertEqual(lines(agg(USER_A))[0][1], "4")
		self.assertEqual(lines(agg(USER_B))[0][1], "3")  # user permission: party one only

	def test_sum_is_split_by_currency_and_formatted(self):
		result = agg(USER_A, function="sum", field="amount")
		rows = {r[3]: r for r in lines(result)}
		self.assertEqual(set(rows), {"CHF", "EUR"})
		self.assertEqual(rows["CHF"][2], "1300.0")  # raw
		self.assertIn("1", rows["CHF"][1])
		self.assertNotEqual(rows["CHF"][1], rows["CHF"][2])  # formatted for the site
		self.assertEqual(lines(agg(USER_B, function="sum", field="amount"))[0][2], "300.0")

	def test_group_by_link_and_filters(self):
		result = agg(USER_A, function="sum", field="qty", group_by="customer", filters={"currency": "CHF"})
		self.assertEqual(
			{r[0]: r[2] for r in lines(result)}, {"Toolfix Party One": "5", "Toolfix Party Two": "1"}
		)

	def test_grouped_numbers_ask_for_a_chart_and_a_single_number_does_not(self):
		grouped = agg(USER_A, function="sum", field="qty", group_by="customer")
		self.assertIn("chart", grouped.data["display"])
		self.assertNotIn("display", agg(USER_A).data)

	def test_group_by_month_is_ascending(self):
		result = agg(USER_A, function="count", group_by="posting_date")
		self.assertEqual([r[0] for r in lines(result)], ["2026-11", "2026-12"])
		self.assertEqual([r[1] for r in lines(result)], ["1", "3"])
		day = agg(USER_A, group_by="posting_date", period="day", filters={"status": "Open"})
		self.assertEqual(len(lines(day)), 3)
		year = agg(USER_A, group_by="posting_date", period="year")
		self.assertEqual(lines(year), [["2026", "4", "4"]])

	def test_min_max_avg(self):
		self.assertEqual(lines(agg(USER_A, function="max", field="qty"))[0][2], "4")
		self.assertEqual(lines(agg(USER_A, function="avg", field="qty"))[0][2], "1.75")
		latest = agg(USER_A, function="max", field="posting_date")
		self.assertIn("2026", latest.data["rows"])

	def test_level_one_field_is_not_available_to_a_plain_reader(self):
		self.assertTrue(agg(USER_A, function="sum", field="margin").ok)
		for args in (
			{"function": "sum", "field": "margin"},
			{"group_by": "margin"},
			{"filters": {"margin": 1}},
		):
			result = agg(USER_B, **args)
			self.assertEqual((result.ok, result.error_code), (False, "field_not_available"), args)

	def test_denied_and_invalid(self):
		self.assertEqual(agg(USER_C).error_code, "not_found_or_denied")
		bad = [
			{"function": "sum"},
			{"function": "sum", "field": "title"},
			{"function": "sum", "field": "token"},
			{"period": "month"},
			{"group_by": "note"},
			{"function": "median", "field": "qty"},
			{"limit": 51},
		]
		for args in bad:
			self.assertFalse(agg(USER_A, **args).ok, args)
		self.assertFalse(run(USER_A, "aggregate_records", {"doctype": "Compass Settings"}).ok)

	def test_group_limit_and_has_more(self):
		result = agg(USER_A, group_by="status", limit=1)
		self.assertEqual(len(lines(result)), 1)
		self.assertTrue(result.data["has_more"])

	def test_closed_app_is_refused(self):
		with patch("compass_ai.tools.records.require_app_records", side_effect=PermissionError):
			self.assertFalse(agg(USER_A).ok)

	def test_grouped_link_the_user_may_not_open_is_masked(self):
		with patch("compass_ai.tools.aggregate._link_ok", return_value=False):
			result = agg(USER_A, group_by="customer")
		self.assertNotIn("Toolfix Party", result.data["rows"])
