from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import app_access, boot, frontend_assets
from compass_ai.tests.helpers import as_user, make_user

ASSETS = frontend_assets.DeskAssets("/a/b.js", ("/a/b.css",), "/a/f.css", ())


class TestBootSession(IntegrationTestCase):
	def test_two_users(self):
		a = make_user("p25-a@example.com", ("Compass User",))
		b = make_user("p25-b@example.com")
		with (
			patch.object(boot.frontend_assets, "desk_assets", return_value=ASSETS),
			patch.object(boot.providers, "ai_state") as state,
		):
			state.return_value = frappe._dict(kind="active", rag="off")
			with as_user(a):
				got = boot.desk_boot(a)
			with as_user(b):
				denied = boot.desk_boot(b)
		self.assertTrue(got["bubble_allowed"])
		self.assertIsNone(got["limit"])
		self.assertEqual(got["assets"]["bubble_js"], "/a/b.js")
		self.assertEqual(got["records"], app_access.records_by_module())
		self.assertEqual(denied, {"bubble_allowed": False})

	def test_no_assets_means_no_bubble(self):
		a = make_user("p25-a@example.com", ("Compass User",))
		with (
			patch.object(boot.frontend_assets, "desk_assets", return_value=None),
			patch.object(boot.providers, "ai_state") as state,
		):
			state.return_value = frappe._dict(kind="active", rag="off")
			self.assertEqual(boot.desk_boot(a), {"bubble_allowed": False})

	def test_exception_does_not_break_desk(self):
		info = frappe._dict()
		with (
			patch.object(boot, "desk_boot", side_effect=RuntimeError("x")),
			patch.object(boot.frappe, "log_error") as log,
		):
			boot.boot_session(info)
		self.assertEqual(info.compass, {"bubble_allowed": False})
		log.assert_called_once()
