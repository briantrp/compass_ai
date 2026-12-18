from __future__ import annotations

import json

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.compass_ai.doctype.compass_provider.compass_provider import url_problem
from compass_ai.install import ensure_roles
from compass_ai.tests.helpers import as_user, make_user

SECRET = "sk-test-secret-value-123"  # noqa: S105 - test value
URL = "https://api.example.com/v1"


def _new(name: str, kind: str = "chat", **over):
	data = {
		"doctype": "Compass Provider",
		"provider_name": name,
		"kind": kind,
		"base_url": URL,
		"model": "m1",
		"api_key": SECRET,
	}
	data.update(over)
	return frappe.get_doc(data)


def _reload(name: str):
	return frappe.get_doc("Compass Provider", name)


class TestCompassProvider(IntegrationTestCase):
	def setUp(self):
		ensure_roles()

	def tearDown(self):
		frappe.set_user("Administrator")
		settings = frappe.get_doc("Compass Settings")
		settings.chat_provider = settings.embedding_provider = None
		settings.save(ignore_permissions=True)
		for name in frappe.get_all("Compass Provider", pluck="name"):
			frappe.delete_doc("Compass Provider", name, force=True)

	def test_url_rules_reject_credentials_query_and_bad_scheme(self):
		self.assertIsNone(url_problem(URL))
		self.assertEqual(url_problem("ftp://x.com"), "scheme")
		self.assertEqual(url_problem("https://"), "host")
		self.assertEqual(url_problem("https://u:p@x.com"), "credentials")
		self.assertEqual(url_problem("https://x.com/?a=1"), "query")
		self.assertEqual(url_problem("https://x.com/#f"), "query")
		self.assertEqual(url_problem("https://x.com/" + "a" * 300), "too_long")
		with self.assertRaises(frappe.ValidationError):
			_new("bad-url", base_url="https://u:p@x.com").insert(ignore_permissions=True)
		_new("good-url").insert(ignore_permissions=True)

	def test_key_is_stars_after_save_and_placeholder_keeps_secret(self):
		doc = _new("key-test").insert(ignore_permissions=True)
		self.assertTrue(doc.flags.api_key_changed)
		self.assertEqual(set(doc.api_key), {"*"})
		self.assertNotIn(SECRET, json.dumps(doc.as_dict(), default=str))
		self.assertEqual(doc.get_password("api_key"), SECRET)
		loaded = _reload("key-test")
		loaded.model = "m1"
		loaded.save(ignore_permissions=True)
		self.assertFalse(loaded.flags.api_key_changed)
		self.assertEqual(loaded.get_password("api_key"), SECRET)
		loaded.api_key = "sk-new-value"
		loaded.save(ignore_permissions=True)
		self.assertTrue(loaded.flags.api_key_changed)
		self.assertEqual(loaded.get_password("api_key"), "sk-new-value")

	def test_host_change_resets_approval_and_test_state(self):
		doc = _new("reset-test").insert(ignore_permissions=True)
		prepared = {
			"allow_private_address": 1,
			"approved_address": "api.example.com:443",
			"last_test_ok": 1,
			"last_test_error_kind": "x",
			"embedding_dimension": 8,
		}
		frappe.db.set_value("Compass Provider", doc.name, prepared)
		doc = _reload(doc.name)
		doc.price_in_per_1m = 3
		doc.save(ignore_permissions=True)
		self.assertEqual(_reload(doc.name).last_test_ok, 1)
		doc = _reload(doc.name)
		doc.model = "m2"
		doc.save(ignore_permissions=True)
		after = _reload(doc.name)
		self.assertEqual(after.last_test_ok, 0)
		self.assertEqual(after.approved_address, "api.example.com:443")
		doc = _reload(doc.name)
		doc.base_url = "https://other.example.com/v1"
		doc.save(ignore_permissions=True)
		after = _reload(doc.name)
		self.assertEqual(after.approved_address or "", "")
		self.assertEqual(after.allow_private_address, 0)

	def test_kind_cannot_change_after_insert(self):
		doc = _new("kind-test").insert(ignore_permissions=True)
		doc.kind = "embedding"
		with self.assertRaises(frappe.CannotChangeConstantError):
			doc.save(ignore_permissions=True)

	def test_delete_provider_in_use_is_refused(self):
		used = _new("used-prov").insert(ignore_permissions=True)
		free = _new("free-prov").insert(ignore_permissions=True)
		settings = frappe.get_doc("Compass Settings")
		settings.chat_provider = used.name
		settings.save(ignore_permissions=True)
		with self.assertRaises(frappe.LinkExistsError):
			frappe.delete_doc("Compass Provider", used.name)
		frappe.delete_doc("Compass Provider", free.name)
		self.assertFalse(frappe.db.exists("Compass Provider", free.name))

	def test_slot_with_wrong_kind_is_refused(self):
		emb = _new("emb-prov", kind="embedding").insert(ignore_permissions=True)
		settings = frappe.get_doc("Compass Settings")
		settings.chat_provider = emb.name
		with self.assertRaises(frappe.ValidationError):
			settings.save(ignore_permissions=True)

	def test_two_user_admin_allowed_others_denied(self):
		a = make_user("prov-a@example.com", ("Compass Admin",))
		b = make_user("prov-b@example.com", ("Compass User",))
		c = make_user("prov-c@example.com", ("System Manager",))
		with as_user(a):
			doc = _new("perm-test").insert()
			doc.model = "m3"
			doc.approved_address = "evil.example.com:443"
			doc.save()
			self.assertTrue(frappe.has_permission("Compass Provider", "read", doc.name))
		self.assertEqual(_reload("perm-test").approved_address or "", "")
		for user in (b, c):
			with as_user(user):
				self.assertFalse(frappe.has_permission("Compass Provider", "read", "perm-test"))
