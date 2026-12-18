from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from compass_ai import retention
from compass_ai.constants import STALE_MESSAGE_S
from compass_ai.tests.integration.retention_helpers import make_conversation, make_user

OWNER = "stale-a@example.com"


class TestStaleMessages(IntegrationTestCase):
	def setUp(self):
		make_user(OWNER, ("System Manager",))
		frappe.db.delete("Compass Message")
		frappe.db.delete("Compass Conversation")

	def _assistant(self, conv: str) -> str:
		return frappe.db.get_value("Compass Message", {"conversation": conv, "role": "assistant"})

	def test_old_running_becomes_interrupted_others_untouched(self):
		old, young, done = (make_conversation(OWNER, 0, running=r) for r in (True, True, False))
		frappe.db.set_value(
			"Compass Message",
			self._assistant(old),
			"creation",
			add_to_date(now_datetime(), seconds=-STALE_MESSAGE_S - 5),
			update_modified=False,
		)
		frappe.db.set_value(
			"Compass Message",
			self._assistant(done),
			"creation",
			add_to_date(now_datetime(), seconds=-STALE_MESSAGE_S - 5),
			update_modified=False,
		)
		self.assertEqual(retention.mark_stale_messages(), 1)
		get = lambda c: frappe.db.get_value(  # noqa: E731
			"Compass Message", self._assistant(c), ["status", "error_kind"], as_dict=True
		)
		self.assertEqual(get(old), {"status": "error", "error_kind": "interrupted"})
		self.assertEqual(get(young).status, "running")
		self.assertEqual(get(done).status, "done")
