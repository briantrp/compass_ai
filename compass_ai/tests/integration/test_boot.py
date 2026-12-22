from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import boot
from compass_ai.tests.integration.chat_api_helpers import ACTIVE, ADMIN, NOROLE, A, setup_users
from compass_ai.types import DailyLimit


class TestBoot(IntegrationTestCase):
	def setUp(self):
		setup_users()

	def test_by_role_provider_host_only_and_iso_limit(self):
		limit = DailyLimit(1, 10, "2026-12-19T00:00:00+01:00")
		row = frappe._dict(base_url="https://user:pw@api.example.com:8443/v1/secret?k=1", model="m1")
		settings = frappe.get_cached_doc("Compass Settings")
		with (
			patch("compass_ai.providers.ai_state", return_value=ACTIVE),
			patch("compass_ai.usage.daily_limit", return_value=limit),
			patch("compass_ai.boot.frappe.db.get_value", return_value=row),
			patch.object(settings, "chat_provider", "Prov"),
		):
			data = boot.build_boot(A)
			desk = boot.build_boot(A, with_limit=False)
			admin = boot.build_boot(ADMIN)
			norole = boot.build_boot(NOROLE)
		self.assertTrue(data.can_chat and data.bubble_allowed)
		self.assertEqual(data.provider, {"label": "Prov", "model": "m1", "host": "api.example.com"})
		self.assertNotIn("secret", repr(data))
		self.assertEqual(data.limit.resets_at, limit.resets_at)
		self.assertIsNone(desk.limit)
		self.assertTrue(admin.access["admin"] and not admin.can_chat and admin.provider is None)
		self.assertFalse(norole.can_chat)
		self.assertEqual(data.data_kinds, boot.DATA_KINDS)

	def test_write_switch(self):
		settings = frappe.get_cached_doc("Compass Settings")
		for enabled, writes, expected in ((1, 1, True), (1, 0, False), (0, 1, False)):
			with (
				self.subTest(enabled=enabled, writes=writes),
				patch.object(settings, "enabled", enabled),
				patch.object(settings, "write_actions_enabled", writes),
				patch("frappe.get_cached_doc", autospec=True, return_value=settings),
			):
				self.assertIs(boot.build_boot(A, with_limit=False).writes_enabled, expected)

	def test_reads_settings_from_cache(self):
		with (
			patch("frappe.get_cached_doc", autospec=True, wraps=frappe.get_cached_doc) as cached,
			patch("frappe.get_doc", autospec=True) as get_doc,
		):
			boot.build_boot(ADMIN, with_limit=False)
		self.assertTrue(any(c.args[0] == "Compass Settings" for c in cached.call_args_list))
		for call in get_doc.call_args_list:
			self.assertNotEqual(call.args[:1], ("Compass Settings",))
