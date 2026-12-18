from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.constants import ROLE_USER
from compass_ai.tests.helpers import as_user, make_user
from compass_ai.www.compass import index


class TestWwwCompass(IntegrationTestCase):
	def test_login_redirect_target_encodes_path(self):
		self.assertEqual(index.login_redirect_target("/compass/chat"), "/login?redirect-to=%2Fcompass%2Fchat")

	def test_guest_is_redirected(self):
		with as_user("Guest"):
			frappe.local.request = frappe._dict(path="/compass/chat")
			with self.assertRaises(frappe.Redirect):
				index.get_context(frappe._dict())
			self.assertIn("/login?redirect-to=", frappe.local.flags.redirect_location)

	def test_user_gets_payload_and_stable_token(self):
		user = make_user("compass-www@example.com", (ROLE_USER,))
		with as_user(user):
			context = frappe._dict()
			index.get_context(context)
			first = context.payload["transport"]["csrf_token"]
			again = frappe._dict()
			index.get_context(again)
		self.assertTrue(first)
		self.assertEqual(first, again.payload["transport"]["csrf_token"])
		self.assertIn("lang", context.payload["transport"])
		boot = context.payload["boot"]
		self.assertTrue(boot["access"]["user"])
		self.assertFalse(boot["access"]["admin"])

	def test_transport_carries_first_name_for_the_greeting(self):
		user = make_user("compass-www-name@example.com", (ROLE_USER,))
		frappe.db.set_value("User", user, "first_name", "Kim")
		with as_user(user):
			context = frappe._dict()
			index.get_context(context)
		self.assertEqual(context.payload["transport"]["first_name"], "Kim")
