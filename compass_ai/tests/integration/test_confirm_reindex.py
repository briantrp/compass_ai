from __future__ import annotations

import inspect
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.api import admin
from compass_ai.constants import ROLE_ADMIN, ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.tests.helpers import as_user, make_user

ENQUEUE = "compass_ai.ops.frappe.enqueue"
SIGNATURE = "compass_ai.ops.state.current_signature"


def _set_state(value: str) -> None:
	frappe.db.set_single_value("Compass Settings", "rag_state", value, update_modified=False)


class TestConfirmReindex(IntegrationTestCase):
	def setUp(self):
		ensure_roles()
		self.admin = make_user("p15b-admin@example.com", (ROLE_ADMIN,))
		self.user = make_user("p15b-user@example.com", (ROLE_USER,))
		self.previous = frappe.db.get_single_value("Compass Settings", "rag_state")
		_set_state("needs_reindex")

	def tearDown(self):
		frappe.set_user("Administrator")
		_set_state(self.previous or "off")

	def test_only_admin(self):
		for user in (self.user, "Guest"):
			with as_user(user), patch(ENQUEUE) as enqueue, self.assertRaises(frappe.PermissionError):
				admin.confirm_reindex("x")
			enqueue.assert_not_called()

	def test_wrong_signature(self):
		with as_user(self.admin), patch(SIGNATURE, return_value="a|b|3"), patch(ENQUEUE) as enqueue:
			with self.assertRaises(frappe.ValidationError) as ctx:
				admin.confirm_reindex("old")
		self.assertTrue(str(ctx.exception).startswith("stale_signature:"))
		enqueue.assert_not_called()

	def test_state_not_needs_reindex(self):
		_set_state("ready")
		with as_user(self.admin), patch(SIGNATURE, return_value="s"), patch(ENQUEUE) as enqueue:
			with self.assertRaises(frappe.ValidationError) as ctx:
				admin.confirm_reindex("s")
		self.assertTrue(str(ctx.exception).startswith("stale_signature:"))
		enqueue.assert_not_called()

	def test_success(self):
		with as_user(self.admin), patch(SIGNATURE, return_value="s"), patch(ENQUEUE) as enqueue:
			self.assertEqual(admin.confirm_reindex("s"), {"ok": True})
		enqueue.assert_called_once()
		self.assertEqual(enqueue.call_args.kwargs["job_id"], "compass_rebuild")
		self.assertEqual(frappe.db.get_single_value("Compass Settings", "rag_state"), "reindexing")

	def test_post_only_and_rate_limited(self):
		self.assertIn("POST", frappe.allowed_http_methods_for_whitelisted_func[admin.confirm_reindex])
		self.assertIn("rate_limit", inspect.getsource(admin))
