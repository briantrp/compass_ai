from __future__ import annotations

import unittest

import frappe
from frappe.tests import IntegrationTestCase


class TestUsageIndex(IntegrationTestCase):
	def test_sum_query_uses_date_user_index(self):
		indexes = frappe.db.sql("SHOW INDEX FROM `tabCompass Usage Day`", as_dict=True)
		if not any(i["Key_name"] == "date_user_index" for i in indexes):
			raise unittest.SkipTest("date_user_index missing, P11 ensure_indexes has not run")
		plan = frappe.db.sql(
			"EXPLAIN SELECT SUM(tokens_in + tokens_out) FROM `tabCompass Usage Day` "
			"WHERE `date` = %(d)s AND `user` = %(u)s",
			{"d": "2026-01-01", "u": "a@example.com"},
			as_dict=True,
		)
		self.assertIn("date_user_index", str(plan))
