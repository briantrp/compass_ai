from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from compass_ai import retention
from compass_ai.tests.integration.retention_helpers import make_conversation, make_user, setup_settings

OWNER = "retention-a@example.com"


def _exists(name: str) -> bool:
	return bool(frappe.db.exists("Compass Conversation", name))


class TestRetention(IntegrationTestCase):
	def setUp(self):
		make_user(OWNER, ("System Manager",))
		frappe.db.delete("Compass Message")
		frappe.db.delete("Compass Conversation")
		# retention.run() commits, so usage rows of an earlier test run survive the rollback
		frappe.db.delete("Compass Usage Day", {"user": OWNER})
		setup_settings(30)

	def test_cutoff_and_creation_fallback(self):
		old, young = make_conversation(OWNER, 31), make_conversation(OWNER, 29)
		never = make_conversation(OWNER, 31, with_last=False)
		fresh_never = make_conversation(OWNER, 1, with_last=False)
		self.assertEqual(retention.run(), 2)
		self.assertFalse(_exists(old))
		self.assertFalse(_exists(never))
		self.assertTrue(_exists(young))
		self.assertTrue(_exists(fresh_never))
		self.assertFalse(frappe.db.exists("Compass Message", {"conversation": old}))

	def test_running_answer_is_skipped_and_does_not_block_batch(self):
		busy = make_conversation(OWNER, 90, running=True)
		old = make_conversation(OWNER, 90)
		with patch.object(retention, "RETENTION_BATCH", 1):
			self.assertEqual(retention.run(), 1)
		self.assertTrue(_exists(busy))
		self.assertFalse(_exists(old))

	def test_max_per_run(self):
		for _ in range(10):
			make_conversation(OWNER, 90)
		with (
			patch.object(retention, "RETENTION_MAX_PER_RUN", 4),
			patch.object(retention, "RETENTION_BATCH", 3),
		):
			self.assertEqual(retention.run(), 4)
		self.assertEqual(frappe.db.count("Compass Conversation"), 6)

	def test_retention_days_zero_deletes_nothing(self):
		old = make_conversation(OWNER, 900)
		for value in (0, None):
			frappe.db.set_single_value("Compass Settings", "retention_days", value)
			self.assertEqual(retention.run(), 0)
		self.assertTrue(_exists(old))

	def test_usage_rows_older_than_400_days(self):
		for days in (401, 399):
			frappe.get_doc(
				{
					"doctype": "Compass Usage Day",
					"date": add_days(nowdate(), -days),
					"user": OWNER,
					"provider": f"p{days}",
					"tool": "",
				}
			).insert(ignore_permissions=True)
		retention.run()
		left = frappe.get_all("Compass Usage Day", filters={"user": OWNER}, pluck="provider")
		self.assertEqual(left, ["p399"])
