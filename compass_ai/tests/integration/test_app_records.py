"""The per-app records switch: a switched-off app is unreadable for Kai in every path, also for
Administrator, and the answer equals the one for an unknown DocType."""

from __future__ import annotations

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from compass_ai import app_access, field_access
from compass_ai.chat import page_context
from compass_ai.chat.context import can_read_context
from compass_ai.patches.v0_1_0 import set_records_enabled
from compass_ai.summary import service as summary_service
from compass_ai.tests.helpers import as_user
from compass_ai.tests.tool_fixtures import (
	ITEM,
	PARTY,
	PARTY_ONE,
	USER_A,
	USER_B,
	drop_tool_data,
	make_item,
	make_tool_doctypes,
	make_tool_users,
)
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context

GATED = "gatedapp"
APP_OF = "compass_ai.app_access.app_of_doctype"
APPS_ON = "compass_ai.app_access.records_apps"


class TestDecide(UnitTestCase):
	def test_rule(self):
		self.assertTrue(app_access.decide("erpnext", {"erpnext"}))
		self.assertFalse(app_access.decide("erpnext", {"frappe"}))
		self.assertFalse(app_access.decide("erpnext", set()))
		self.assertFalse(app_access.decide(None, {"erpnext"}))  # app unknown: closed
		self.assertTrue(app_access.decide("compass_ai", set()))


def run(user: str, tool: str, args: dict):
	with as_user(user):
		ctx = new_tool_context(user, "c", "m", frozenset())
		return registry.call(tool, json.dumps(args), ctx)


class RecordsGateCase(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_tool_doctypes()
		make_tool_users()
		cls.item = make_item("Alpha", PARTY_ONE)
		frappe.db.commit()  # read_only() in the registry needs a clean transaction

	@classmethod
	def tearDownClass(cls):
		drop_tool_data()
		super().tearDownClass()

	def setUp(self):
		frappe.db.rollback()
		registry.clear_catalog_cache()

	def gated(self, *, allowed: bool = False, only: str = ITEM):
		"""Put `only` (default: the item DocType) into app GATED; everything else stays in compass_ai."""
		apps = frozenset({GATED}) if allowed else frozenset()
		return (
			patch(APP_OF, side_effect=lambda dt: GATED if dt == only else "compass_ai"),
			patch(APPS_ON, return_value=apps),
		)

	def test_tools_answer_like_an_unknown_doctype(self):
		unknown = run(USER_A, "search_records", {"doctype": "Toolfix Nope"})
		for user in (USER_A, "Administrator"):
			a, b = self.gated()
			with a, b:
				cases = [
					("search_records", {"doctype": ITEM}),
					("count_records", {"doctype": ITEM}),
					("get_record", {"doctype": ITEM, "name": self.item}),
					("read_comments", {"doctype": ITEM, "name": self.item}),
				]
				for tool, args in cases:
					res = run(user, tool, args)
					self.assertFalse(res.ok, (user, tool))
					self.assertEqual((res.error_code, res.data), (unknown.error_code, unknown.data))

	def test_app_on_works_and_permissions_still_apply(self):
		a, b = self.gated(allowed=True)
		with a, b:
			self.assertTrue(run(USER_A, "search_records", {"doctype": ITEM}).ok)
			self.assertTrue(run(USER_A, "get_record", {"doctype": ITEM, "name": self.item}).ok)
			# user B has no rights on the item's party: a switched-on app grants nothing extra
			other = make_item("Beta", "Toolfix Party Two")
			frappe.db.commit()
			self.assertFalse(run(USER_B, "get_record", {"doctype": ITEM, "name": other}).ok)

	def test_link_to_switched_off_app_is_masked(self):
		a, b = self.gated(allowed=True, only=ITEM)
		with a, b:
			rec = run(USER_A, "get_record", {"doctype": ITEM, "name": self.item}).data
			self.assertEqual(rec["fields"]["party"], PARTY_ONE)
			self.assertEqual(rec["link_targets"]["party"], PARTY)
		with (
			patch(APP_OF, side_effect=lambda dt: "other" if dt == PARTY else GATED),
			patch(APPS_ON, return_value=frozenset({GATED})),
		):
			rec = run(USER_A, "get_record", {"doctype": ITEM, "name": self.item}).data
			self.assertNotEqual(rec["fields"]["party"], PARTY_ONE)
			self.assertNotIn("link_targets", rec)

	def test_page_context_conversation_context_snapshot_and_summary(self):
		ref = page_context.PageRef(ITEM, self.item)
		with as_user(USER_A):
			self.assertEqual(page_context.check(ref, USER_A), "ok")
			a, b = self.gated()
			with a, b:
				self.assertEqual(page_context.check(ref, USER_A), "not_permitted")
				self.assertEqual(page_context.build(ref, USER_A).status, "not_permitted")
				self.assertFalse(can_read_context(ITEM, self.item, USER_A))
				with self.assertRaises(frappe.PermissionError):
					field_access.snapshot(ITEM, self.item, USER_A)
				self.assertFalse(summary_service.may_read(ITEM, self.item, USER_A))
				self.assertFalse(summary_service.is_summary_enabled(ITEM))
			self.assertTrue(summary_service.may_read(ITEM, self.item, USER_A))

	def test_real_setting_decides(self):
		settings = frappe.get_doc("Compass Settings")
		settings.set("apps", [{"app": "frappe", "rag_enabled": 0, "records_enabled": 0}])
		settings.save(ignore_permissions=True)
		self.assertFalse(app_access.app_records_allowed("ToDo"))
		settings.set("apps", [{"app": "frappe", "rag_enabled": 0, "records_enabled": 1}])
		settings.save(ignore_permissions=True)
		self.assertTrue(app_access.app_records_allowed("ToDo"))
		with self.assertRaises(frappe.DoesNotExistError):
			app_access.app_records_allowed("Toolfix Nope")

	def test_records_by_module_agrees_with_the_server_check(self):
		for apps in (frozenset(), frozenset({"frappe"})):
			with patch(APPS_ON, return_value=apps):
				got = app_access.records_by_module()
				self.assertEqual(got["modules"]["desk"], app_access.app_records_allowed("ToDo"))
				self.assertEqual(got["custom"], "frappe" in apps)
				self.assertTrue(got["modules"]["compass_ai"])

	def test_custom_doctype_without_module_app_follows_frappe(self):
		with patch("compass_ai.app_access.get_module_app", side_effect=frappe.DoesNotExistError):
			self.assertEqual(app_access.app_of_doctype(ITEM), "frappe")  # test DocTypes are custom
			with patch.object(frappe.get_meta(ITEM), "custom", 0):
				self.assertIsNone(app_access.app_of_doctype(ITEM))


class TestPatch(IntegrationTestCase):
	def test_follows_rag_and_is_idempotent(self):
		settings = frappe.get_doc("Compass Settings")
		settings.set(
			"apps",
			[
				{"app": "erpnext", "rag_enabled": 1, "records_enabled": 0},
				{"app": "hrms", "rag_enabled": 0, "records_enabled": 0},
			],
		)
		settings.save(ignore_permissions=True)
		for _ in range(2):
			set_records_enabled.execute()
			rows = {
				r.app: r.records_enabled
				for r in frappe.get_all(
					"Compass App Access",
					filters={"parent": "Compass Settings"},
					fields=["app", "records_enabled"],
				)
			}
			self.assertEqual(rows, {"erpnext": 1, "hrms": 0})
		frappe.db.rollback()
