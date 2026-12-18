from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime

from compass_ai import retention
from compass_ai.tests.integration.retention_helpers import make_conversation, make_user

OWNER = "retention-q@example.com"


class TestRetentionQueries(IntegrationTestCase):
	def setUp(self):
		make_user(OWNER, ("System Manager",))
		frappe.db.delete("Compass Message")
		frappe.db.delete("Compass Conversation")

	def _count_queries(self, size: int) -> int:
		for _ in range(size):
			make_conversation(OWNER, 90)
		names = retention._select_batch(add_days(now_datetime(), -30), size)
		self.assertEqual(len(names), size)
		calls = 0
		original = frappe.db.sql

		def counting(*args, **kwargs):
			nonlocal calls
			calls += 1
			return original(*args, **kwargs)

		frappe.db.sql = counting
		try:
			retention._delete_conversations(names)
		finally:
			frappe.db.sql = original
		return calls

	def test_query_count_is_constant_per_batch(self):
		small = self._count_queries(10)
		large = self._count_queries(60)
		self.assertEqual(small, large)
