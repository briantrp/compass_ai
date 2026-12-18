from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import boot
from compass_ai.api import chat
from compass_ai.tests.integration.chat_api_helpers import (
	A,
	B,
	call,
	make_conv,
	message_of,
	setup_users,
)
from compass_ai.types import AIState


class TestProviderChoiceAndConfirm(IntegrationTestCase):
	def setUp(self):
		setup_users()

	def test_boot_lists_the_active_chat_provider(self):
		row = frappe._dict(base_url="https://llm.example.test/v1", model="m1")
		settings = frappe.get_cached_doc("Compass Settings")
		with (
			patch("compass_ai.providers.ai_state", return_value=AIState("active", "off_ai")),
			patch("compass_ai.boot.frappe.db.get_value", return_value=row),
			patch.object(settings, "chat_provider", "Prov"),
		):
			data = boot.build_boot(A, with_limit=False)
		self.assertEqual(data.chat_providers, ({"name": "Prov", "label": "Prov", "model": "m1"},))

	def test_unknown_provider_falls_back_to_the_default(self):
		doc = frappe._dict(chat_provider="Active One")
		with patch("compass_ai.api.chat.frappe.get_cached_doc", return_value=doc):
			self.assertEqual(chat._chosen_provider("Active One"), "Active One")
			self.assertEqual(chat._chosen_provider("Other"), "Active One")
			self.assertEqual(chat._chosen_provider(None), "Active One")

	def test_confirm_tool_refuses_clearly_and_checks_ownership_first(self):
		conv = make_conv(A)
		msg = message_of(conv, "assistant")
		with self.assertRaises(frappe.ValidationError) as exc:
			call(A, chat.confirm_tool, msg, "c1", True)
		self.assertTrue(str(exc.exception).startswith("no_confirmation"))
		with self.assertRaises(frappe.PermissionError):
			call(B, chat.confirm_tool, msg, "c1", True)
