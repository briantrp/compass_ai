from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import providers
from compass_ai.exceptions import AIOff

SECRET = "sk-test-secret-value-123"  # noqa: S105 - test value


def _provider(name: str, kind: str = "chat", key: str = SECRET):
	doc = frappe.get_doc(
		{
			"doctype": "Compass Provider",
			"provider_name": name,
			"kind": kind,
			"base_url": "https://api.example.com/v1",
			"model": "m",
			"api_key": key,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc


def _set_settings(**values) -> None:
	settings = frappe.get_doc("Compass Settings")
	settings.update(values)
	settings.save(ignore_permissions=True)


class TestProvidersState(IntegrationTestCase):
	def setUp(self):
		_set_settings(enabled=0, chat_provider=None, embedding_provider=None)

	def tearDown(self):
		_set_settings(enabled=0, chat_provider=None, embedding_provider=None)
		for name in frappe.get_all("Compass Provider", pluck="name"):
			frappe.delete_doc("Compass Provider", name, force=True)

	def test_ai_state_follows_settings_and_test_flag(self):
		self.assertEqual(providers.ai_state().kind, "off_disabled")
		_set_settings(enabled=1)
		self.assertEqual(providers.ai_state().kind, "off_no_provider")
		p = _provider("state-chat")
		_set_settings(chat_provider=p.name)
		self.assertEqual(providers.ai_state().kind, "off_untested")
		frappe.db.set_value("Compass Provider", p.name, "last_test_ok", 1)
		self.assertEqual(providers.ai_state().kind, "active")

	def test_client_returns_key_and_hides_it_in_repr(self):
		p = _provider("client-chat")
		_set_settings(chat_provider=p.name)
		cfg = providers.client("chat")
		self.assertEqual(cfg.api_key, SECRET)
		self.assertNotIn(SECRET, repr(cfg))

	def test_client_without_provider_raises_ai_off(self):
		with self.assertRaises(AIOff):
			providers.client("embedding")
