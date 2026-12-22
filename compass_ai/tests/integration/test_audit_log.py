"""Built-in audit sink, the DocType rules, the admin list endpoint and retention."""

from __future__ import annotations

import json

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import audit, audit_store
from compass_ai.api import admin
from compass_ai.constants import ROLE_ADMIN, ROLE_USER
from compass_ai.install import ensure_roles, ensure_settings
from compass_ai.tests.helpers import as_user, make_user

DOCTYPE = "Compass Audit Event"
ADMIN = "audit-log-admin@example.com"
PLAIN = "audit-log-user@example.com"
MANAGER = "audit-log-manager@example.com"
MARK = "audit-log-probe"


class TestAuditLog(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_roles()
		ensure_settings()
		make_user(ADMIN, (ROLE_ADMIN,))
		make_user(PLAIN, (ROLE_USER,))
		make_user(MANAGER, ("System Manager",))
		frappe.db.commit()

	def setUp(self):
		self._cleanup()
		self.addCleanup(self._cleanup)

	def _cleanup(self):
		# the sink commits, so a rollback does not remove its rows
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.db.delete(DOCTYPE, {"entity": MARK})
		frappe.db.commit()

	def _emit(self, entity_id="x", action=audit.SETTINGS_CHANGED, details=None):
		audit.emit_audit(action, MARK, entity_id, details)
		frappe.db.commit()

	def _event(self, entity_id="x"):
		return frappe.get_doc(DOCTYPE, {"entity": MARK, "entity_id": entity_id})

	def test_committed_event_is_stored_by_the_hooked_sink(self):
		self.assertIn("compass_ai.audit_store.record", frappe.get_hooks("compass_audit_sinks"))
		with as_user(ADMIN):
			audit.emit_audit(audit.TOOL_ACTION_PROPOSED, MARK, "x", {"fields": ["title"]})
		self.assertFalse(frappe.db.exists(DOCTYPE, {"entity": MARK}))
		frappe.db.commit()
		frappe.db.rollback()  # the row has to survive: the sink commits it itself
		doc = self._event()
		self.assertEqual((doc.action, doc.user), ("TOOL_ACTION_PROPOSED", ADMIN))
		self.assertEqual(json.loads(doc.details), {"fields": ["title"]})

	def test_rolled_back_action_stores_nothing(self):
		audit.emit_audit(audit.SETTINGS_CHANGED, MARK, "x")
		frappe.db.rollback()
		frappe.db.commit()
		self.assertFalse(frappe.db.exists(DOCTYPE, {"entity": MARK}))

	def test_many_events_of_one_transaction_are_all_stored(self):
		for i in range(300):
			audit.emit_audit(audit.FIELD_BLOCK_CHANGED, MARK, str(i))
		frappe.db.commit()
		self.assertEqual(frappe.db.count(DOCTYPE, {"entity": MARK}), 300)

	def test_events_cannot_be_created_changed_or_deleted_by_anyone(self):
		self._emit()
		name = self._event().name
		for user in (ADMIN, MANAGER, "Administrator"):
			with self.subTest(user=user), as_user(user):
				doc = frappe.get_doc(DOCTYPE, name)
				doc.user = "someone@example.com"
				with self.assertRaises(frappe.PermissionError):
					doc.save()
				with self.assertRaises(frappe.PermissionError):
					frappe.delete_doc(DOCTYPE, name)
				forged = {"doctype": DOCTYPE, "action": "X", "entity": MARK, "timestamp": "2026-01-01"}
				with self.assertRaises(frappe.PermissionError):
					frappe.get_doc(forged).insert()
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc(DOCTYPE, name, force=True, ignore_permissions=True)

	def test_only_admin_and_system_manager_read(self):
		self._emit()
		name = self._event().name
		for user in (ADMIN, MANAGER):
			with self.subTest(user=user), as_user(user):
				self.assertTrue(frappe.has_permission(DOCTYPE, "read", doc=name))
				self.assertIn(name, frappe.get_list(DOCTYPE, filters={"entity": MARK}, pluck="name"))
				for ptype in ("write", "create", "delete"):
					self.assertFalse(frappe.has_permission(DOCTYPE, ptype), ptype)
		with as_user(PLAIN):
			self.assertFalse(frappe.has_permission(DOCTYPE, "read", doc=name))
			with self.assertRaises(frappe.PermissionError):
				frappe.get_list(DOCTYPE)
			with self.assertRaises(frappe.PermissionError):
				audit_store.list_events(audit_store.AuditQuery())

	def test_endpoint_refuses_users_without_the_admin_role(self):
		for user in (PLAIN, "Guest"):
			with self.subTest(user=user), as_user(user):
				with self.assertRaises(frappe.PermissionError):
					admin.list_audit_events()

	def test_endpoint_filters_and_pages(self):
		with as_user(ADMIN):
			audit.emit_audit(audit.TOOL_ACTION_EXECUTED, MARK, "one", {"n": 1})
		self._emit("two", audit.TOOL_ACTION_FAILED)

		def ids(**filters):
			return [e["entity_id"] for e in admin.list_audit_events(entity=MARK, **filters)["items"]]

		today = frappe.utils.nowdate()
		tomorrow = str(frappe.utils.add_days(today, 1))
		with as_user(ADMIN):
			self.assertEqual(ids(), ["two", "one"])
			self.assertEqual(ids(action=audit.TOOL_ACTION_EXECUTED), ["one"])
			self.assertEqual(ids(user="audit-log-admin"), ["one"])
			self.assertEqual(ids(from_date=today, to_date=today), ["two", "one"])
			self.assertEqual(ids(from_date=tomorrow), [])
			self.assertEqual(admin.list_audit_events(entity="two")["items"][0]["entity_id"], "two")
			page = admin.list_audit_events(entity=MARK, page_length=1)
			self.assertTrue(page["has_more"])
			rest = admin.list_audit_events(entity=MARK, page_length=1, start=1)
			self.assertFalse(rest["has_more"])
			self.assertEqual(rest["items"][0]["details"], {"n": 1})

	def test_purge_deletes_only_events_older_than_the_retention(self):
		self._emit("old")
		self._emit("new")
		past = frappe.utils.add_days(frappe.utils.now_datetime(), -31)
		frappe.db.set_value(DOCTYPE, self._event("old").name, "timestamp", past)
		self.addCleanup(self._restore_retention, self._retention())
		frappe.db.set_single_value("Compass Settings", "audit_retention_days", 30)
		self.assertGreaterEqual(audit_store.purge(), 1)
		left = frappe.get_all(DOCTYPE, filters={"entity": MARK}, pluck="entity_id")
		self.assertEqual(left, ["new"])

	def test_purge_without_a_retention_value_deletes_nothing(self):
		self._emit("old")
		frappe.db.set_value(DOCTYPE, self._event("old").name, "timestamp", "2000-01-01 00:00:00")
		self.addCleanup(self._restore_retention, self._retention())
		frappe.db.set_single_value("Compass Settings", "audit_retention_days", 0)
		self.assertEqual(audit_store.purge(), 0)
		self.assertTrue(frappe.db.exists(DOCTYPE, {"entity": MARK}))

	def test_retention_setting_needs_at_least_one_day(self):
		settings = frappe.get_doc("Compass Settings")
		settings.audit_retention_days = 0
		with self.assertRaises(frappe.ValidationError):
			settings.save()

	def test_user_with_events_can_be_deleted(self):
		victim = make_user("audit-log-gone@example.com")
		with as_user(victim):
			audit.emit_audit(audit.SETTINGS_CHANGED, MARK, "gone")
		frappe.db.commit()
		frappe.delete_doc("User", victim, ignore_permissions=True)
		frappe.db.commit()
		self.assertEqual(self._event("gone").user, victim)

	def _retention(self) -> int:
		return frappe.utils.cint(frappe.db.get_single_value("Compass Settings", "audit_retention_days"))

	def _restore_retention(self, value: int) -> None:
		frappe.db.set_single_value("Compass Settings", "audit_retention_days", value)
		frappe.db.commit()
