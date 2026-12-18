from __future__ import annotations

import inspect
import json
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.api import admin
from compass_ai.audit import PROVIDER_PRIVATE_ADDRESS_APPROVED
from compass_ai.constants import ROLE_ADMIN, ROLE_USER
from compass_ai.exceptions import ProviderAuthError, ProviderTimeout
from compass_ai.install import ensure_roles
from compass_ai.tests.helpers import as_user, make_user
from compass_ai.tests.llm_mock import FakeLLM, text_turn

SECRET = "sk-p10-secret-value"  # noqa: S105 - test value
URL = "https://api.example.com/v1"
AUDIT = "compass_ai.admin_service.emit_audit"
CONNECT = "compass_ai.admin_service.connect"


def _provider(name: str, kind: str = "chat", **over):
	data = {
		"doctype": "Compass Provider",
		"provider_name": name,
		"kind": kind,
		"base_url": URL,
		"model": "m1",
		"api_key": SECRET,
	}
	data.update(over)
	return frappe.get_doc(data).insert(ignore_permissions=True)


class TestApiAdmin(IntegrationTestCase):
	def setUp(self):
		ensure_roles()
		self.admin = make_user("p10-admin@example.com", (ROLE_ADMIN,))
		self.user = make_user("p10-user@example.com", (ROLE_USER,))

	def tearDown(self):
		frappe.set_user("Administrator")
		settings = frappe.get_doc("Compass Settings")
		settings.chat_provider = settings.embedding_provider = None
		settings.index_signature = ""
		settings.set("apps", [])
		settings.save(ignore_permissions=True)
		for name in frappe.get_all("Compass Provider", pluck="name"):
			frappe.delete_doc("Compass Provider", name, force=True)

	def _state(self, name: str):
		return frappe.db.get_value(
			"Compass Provider",
			name,
			["last_test_ok", "last_test_at", "last_test_error_kind", "embedding_dimension"],
			as_dict=True,
		)

	# PERM-04
	def test_role_missing_and_token_header(self):
		provider = _provider("perm-p")
		calls = (
			lambda: admin.list_apps(),
			lambda: admin.test_provider(provider.name),
			lambda: admin.approve_private_address(provider.name, "api.example.com:443"),
		)
		for call in calls:
			with as_user(self.user), self.assertRaises(frappe.PermissionError):
				call()
			with as_user(self.admin):
				frappe.local.request = frappe._dict(headers={"Authorization": "token x:y"})
				try:
					with self.assertRaises(frappe.PermissionError):
						call()
				finally:
					frappe.local.request = None
		with as_user(self.admin):
			self.assertIn("items", admin.list_apps())

	def test_list_apps(self):
		settings = frappe.get_doc("Compass Settings")
		settings.append("apps", {"app": "frappe", "rag_enabled": 1})
		settings.append("apps", {"app": "removed_app", "rag_enabled": 1})
		settings.save(ignore_permissions=True)
		with as_user(self.admin):
			items = {i["app"]: i for i in admin.list_apps()["items"]}
		self.assertNotIn("compass_ai", items)
		self.assertTrue(items["frappe"]["rag_enabled"])
		self.assertTrue(items["frappe"]["installed"])
		self.assertFalse(items["removed_app"]["installed"])
		self.assertLessEqual(len(items), 200)

	# API-10
	def test_test_provider_success_chat(self):
		provider = _provider("ok-p")
		with as_user(self.admin), patch(CONNECT, return_value=FakeLLM([text_turn("pong")])):
			result = admin.test_provider(provider.name)
		self.assertTrue(result["ok"])
		state = self._state(provider.name)
		self.assertEqual(state.last_test_ok, 1)
		self.assertIsNotNone(state.last_test_at)
		self.assertNotIn(SECRET, json.dumps(result))

	def test_test_provider_errors_leak_nothing(self):
		provider = _provider("err-p")
		cases = ((ProviderAuthError("sk-leak-detail"), "auth"), (ProviderTimeout("slow"), "timeout"))
		for exc, kind in cases:
			with as_user(self.admin), patch(CONNECT, return_value=FakeLLM([exc])):
				result = admin.test_provider(provider.name)
			self.assertFalse(result["ok"])
			self.assertEqual(result["error_kind"], kind)
			self.assertNotIn("leak", json.dumps(result))
			self.assertNotIn(SECRET, json.dumps(result))
			state = self._state(provider.name)
			self.assertEqual((state.last_test_ok, state.last_test_error_kind), (0, kind))

	def test_blocked_address_is_reported_not_raised(self):
		provider = _provider("blocked-p", base_url="http://169.254.169.254/v1")
		with as_user(self.admin):
			result = admin.test_provider(provider.name)
		self.assertEqual(result["error_kind"], "address_not_allowed")

	def test_embedding_dimension_and_reindex(self):
		provider = _provider("emb-p", kind="embedding")
		settings = frappe.get_doc("Compass Settings")
		settings.embedding_provider = provider.name
		settings.save(ignore_permissions=True)
		fake = lambda: FakeLLM(embeddings=[[0.1, 0.2, 0.3]])  # noqa: E731
		with as_user(self.admin), patch(CONNECT, return_value=fake()):
			result = admin.test_provider(provider.name)
		self.assertEqual(result["dimension"], 3)
		self.assertFalse(result["needs_reindex"])  # no index signature yet
		self.assertEqual(self._state(provider.name).embedding_dimension, 3)
		frappe.db.set_single_value("Compass Settings", "index_signature", "other|m|9")
		with as_user(self.admin), patch(CONNECT, return_value=fake()):
			self.assertTrue(admin.test_provider(provider.name)["needs_reindex"])

	def test_test_uses_stored_state_and_is_rate_limited(self):
		self.assertIn("rate_limit", inspect.getsource(admin).split("def test_provider")[0][-200:])
		provider = _provider("stored-p")
		seen = MagicMock(return_value=FakeLLM([text_turn("pong")]))
		with as_user(self.admin), patch(CONNECT, seen):
			admin.test_provider(provider.name)
		self.assertEqual(seen.call_args.args[0].base_url, URL)
		self.assertEqual(seen.call_args.args[0].api_key, SECRET)

	# API-11
	def test_approve_and_revoke(self):
		provider = _provider("appr-p", base_url="http://10.1.2.3:8080/v1")
		with as_user(self.admin), patch(AUDIT) as audit:
			result = admin.approve_private_address(provider.name, "10.1.2.3:8080")
			self.assertEqual(
				result, {"provider": provider.name, "approved": True, "address": "10.1.2.3:8080"}
			)
			saved = frappe.get_doc("Compass Provider", provider.name)
			self.assertEqual((saved.allow_private_address, saved.approved_address), (1, "10.1.2.3:8080"))
			admin.approve_private_address(provider.name, "10.1.2.3:8080", approve=False)
		saved = frappe.get_doc("Compass Provider", provider.name)
		self.assertEqual((saved.allow_private_address, saved.approved_address or ""), (0, ""))
		details = [c.args[3] for c in audit.call_args_list]
		self.assertEqual(
			details,
			[
				{"approved": True, "address": "10.1.2.3:8080"},
				{"approved": False, "address": "10.1.2.3:8080"},
			],
		)
		self.assertTrue(all(c.args[0] == PROVIDER_PRIVATE_ADDRESS_APPROVED for c in audit.call_args_list))

	def test_wrong_address_and_link_local(self):
		provider = _provider("wrong-p", base_url="http://10.1.2.3:8080/v1")
		local = _provider("local-p", base_url="http://169.254.169.254/v1")
		with as_user(self.admin):
			with self.assertRaises(frappe.ValidationError) as ctx:
				admin.approve_private_address(provider.name, "10.9.9.9:8080")
			self.assertIn("address_changed", str(ctx.exception))
			with self.assertRaises(frappe.ValidationError) as ctx:
				admin.approve_private_address(local.name, "169.254.169.254:80")
			self.assertIn("unsupported", str(ctx.exception))

	def test_direct_write_of_permlevel_field_has_no_effect(self):
		provider = _provider("direct-p")
		with as_user(self.admin):
			try:
				frappe.client.set_value("Compass Provider", provider.name, "allow_private_address", 1)
			except frappe.PermissionError:
				pass
		self.assertEqual(frappe.db.get_value("Compass Provider", provider.name, "allow_private_address"), 0)

	# AUD-01
	def test_address_change_clears_approval_and_audits(self):
		provider = _provider("chg-p", base_url="http://10.1.2.3:8080/v1")
		frappe.db.set_value(
			"Compass Provider",
			provider.name,
			{"allow_private_address": 1, "approved_address": "10.1.2.3:8080"},
		)
		doc = frappe.get_doc("Compass Provider", provider.name)
		doc.base_url = "http://10.9.9.9:8080/v1"
		with patch(AUDIT) as audit:
			doc.save(ignore_permissions=True)
		saved = frappe.get_doc("Compass Provider", provider.name)
		self.assertEqual((saved.allow_private_address, saved.approved_address or ""), (0, ""))
		audit.assert_called_once_with(
			PROVIDER_PRIVATE_ADDRESS_APPROVED,
			"Compass Provider",
			provider.name,
			{"approved": False, "address": "10.1.2.3:8080"},
		)
