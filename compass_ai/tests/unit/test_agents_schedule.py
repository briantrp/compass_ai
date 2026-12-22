from __future__ import annotations

from datetime import datetime, timedelta

from frappe.tests import UnitTestCase

from compass_ai.agents.common import next_run

NOW = datetime(2026, 12, 22, 12, 0, 30)


class TestNextRun(UnitTestCase):
	def test_no_previous_slot(self):
		self.assertEqual(next_run(None, NOW, "hourly"), NOW + timedelta(hours=1))

	def test_stays_on_the_grid(self):
		previous = datetime(2026, 12, 22, 12, 0, 0)
		self.assertEqual(next_run(previous, NOW, "daily"), previous + timedelta(days=1))

	def test_missed_slots_are_not_caught_up(self):
		previous = NOW - timedelta(days=30)
		slot = next_run(previous, NOW, "weekly")
		self.assertTrue(NOW < slot <= NOW + timedelta(weeks=1))

	def test_future_slot_is_kept(self):
		previous = NOW + timedelta(minutes=5)
		self.assertEqual(next_run(previous, NOW, "hourly"), previous)
