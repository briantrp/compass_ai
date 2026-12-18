from __future__ import annotations

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import audit
from compass_ai.constants import ROLE_ADMIN
from compass_ai.tests import audit_sink
from compass_ai.tests.helpers import as_user, make_user

COLLECT = ["compass_ai.tests.audit_sink.collect"]
SECRET = "sk-test-secret-123"
ADMIN = "audit-admin@example.com"


def _hooks_with(paths: list[str]):
	real = frappe.get_hooks

	def fake(hook=None, *args, **kwargs):
		if hook == "compass_audit_sinks":
			return paths
		return real(hook, *args, **kwargs)

	return patch.object(frappe, "get_hooks", autospec=True, side_effect=fake)


def _settings():
	doc = frappe.get_doc("Compass Settings")
	doc.flags.ignore_permissions = False
	return doc


def _provider(name: str = "audit-p1", **values):
	doc = frappe.get_doc(
		{
			"doctype": "Compass Provider",
			"provider_name": name,
			"kind": "chat",
			"base_url": "https://llm.example.com/v1",
			"model": "m1",
			"api_key": SECRET,
			**values,
		}
	)
	doc.insert()
	return doc


class TestAudit(IntegrationTestCase):
	def setUp(self):
		make_user(ADMIN, (ROLE_ADMIN,))
		audit_sink.reset()
		self.addCleanup(audit_sink.reset)
		self.sinks = list(COLLECT)
		patcher = _hooks_with(self.sinks)
		patcher.start()
		self.addCleanup(patcher.stop)
		# a first save gives later saves a baseline for get_doc_before_save
		_settings().save()
		self.flush()
		frappe.set_user(ADMIN)
		self.addCleanup(frappe.set_user, "Administrator")

	def flush(self) -> list:
		frappe.db.after_commit.run()
		events = list(audit_sink.events)
		audit_sink.reset()
		return events

	def test_field_block_change_emits_with_before_and_after(self):
		settings = _settings()
		settings.append("field_blocks", {"document_type": "User", "fieldname": "phone"})
		settings.save()
		events = self.flush()
		self.assertEqual([e.action for e in events], [audit.FIELD_BLOCK_CHANGED])
		self.assertEqual(events[0].user, ADMIN)
		self.assertEqual(events[0].details["after"], {"blocked": ["phone"]})
		self.assertEqual(events[0].details["before"], {"blocked": []})

	def test_app_toggle_emits_with_flag(self):
		settings = _settings()
		settings.append("apps", {"app": "erpnext", "rag_enabled": 1})
		settings.save()
		events = self.flush()
		self.assertEqual([e.action for e in events], [audit.APP_RAG_TOGGLED])
		self.assertEqual(events[0].entity_id, "erpnext")
		self.assertEqual(events[0].details, {"rag_enabled": True})

	def test_tool_override_change_emits_with_kind(self):
		self.assertEqual(self.flush(), [])  # default without a row emits nothing
		settings = _settings()
		settings.append("tool_overrides", {"tool_key": "skill:demo:helper", "enabled": 1})
		settings.save()
		events = self.flush()
		self.assertEqual([e.action for e in events], [audit.TOOL_ENABLED_CHANGED])
		self.assertEqual(events[0].details, {"enabled": True, "kind": "skill"})

	def test_provider_create_update_delete_emit_without_key(self):
		doc = _provider()
		created = self.flush()
		self.assertEqual([e.details["change"] for e in created], ["created"])
		self.assertTrue(created[0].details["api_key_changed"])
		doc = frappe.get_doc("Compass Provider", doc.name)
		doc.model = "m2"
		doc.save()
		updated = self.flush()
		self.assertEqual([e.details["change"] for e in updated], ["updated"])
		self.assertFalse(updated[0].details["api_key_changed"])
		doc.api_key = SECRET + "-new"
		doc.save()
		rotated = self.flush()
		self.assertTrue(rotated[0].details["api_key_changed"])
		doc.delete()
		deleted = self.flush()
		self.assertEqual([e.details["change"] for e in deleted], ["deleted"])
		for event in created + updated + rotated + deleted:
			dump = repr(event) + json.dumps(event.details)
			self.assertNotIn("secret-123", dump)
			self.assertNotIn(str(len(SECRET)), json.dumps(event.details))
			self.assertEqual(event.details["base_url_host"], "llm.example.com")

	def test_slot_change_emits_provider_changed(self):
		provider = _provider("audit-slot")
		self.flush()
		settings = _settings()
		settings.chat_provider = provider.name
		settings.save()
		events = self.flush()
		self.assertEqual([e.action for e in events], [audit.PROVIDER_CHANGED])
		self.assertEqual(events[0].details, {"slot": "chat", "provider": provider.name})
		settings.chat_provider = ""
		settings.save()
		self.flush()

	def test_retention_change_emits(self):
		settings = _settings()
		settings.retention_days = (settings.retention_days or 90) + 1
		settings.save()
		events = self.flush()
		self.assertEqual([e.action for e in events], [audit.RETENTION_CHANGED])
		self.assertEqual(events[0].details, {"retention_days": settings.retention_days})

	def test_summary_doctype_toggle_emits(self):
		settings = _settings()
		settings.append("summary_doctypes", {"document_type": "ToDo"})
		settings.save()
		events = self.flush()
		self.assertEqual([e.action for e in events], [audit.SUMMARY_DOCTYPE_TOGGLED])
		self.assertEqual(events[0].details, {"enabled": True})
		settings.set("summary_doctypes", [])
		settings.save()
		self.assertEqual(self.flush()[0].details, {"enabled": False})

	def test_settings_change_emits_only_changed_keys(self):
		settings = _settings()
		settings.daily_token_limit = (settings.daily_token_limit or 1) + 5
		settings.save()
		events = self.flush()
		self.assertEqual([e.action for e in events], [audit.SETTINGS_CHANGED])
		self.assertEqual(events[0].details, {"daily_token_limit": settings.daily_token_limit})

	def test_save_without_relevant_change_emits_nothing(self):
		frappe.db.set_single_value("Compass Settings", "rag_state", "off")
		_settings().save()
		provider = _provider("audit-price")
		self.flush()
		provider = frappe.get_doc("Compass Provider", provider.name)
		provider.price_in_per_1m = 3
		provider.save()
		self.assertEqual(self.flush(), [])

	def test_failing_sink_does_not_stop_next_sink_or_action(self):
		self.sinks.insert(0, "compass_ai.tests.audit_sink.fail")
		with patch.object(frappe, "logger", autospec=True) as logger:
			audit.emit_audit(audit.SETTINGS_CHANGED, "Compass Settings", "Compass Settings", {"x": 1})
			frappe.db.after_commit.run()
		self.assertEqual(len(audit_sink.events), 1)
		message = str(logger.return_value.warning.call_args)
		self.assertIn("audit_sink.fail", message)
		self.assertIn("RuntimeError", message)
		self.assertNotIn("secret-in-message", message)

	def test_rollback_emits_nothing(self):
		audit.emit_audit(audit.SETTINGS_CHANGED, "Compass Settings", "Compass Settings")
		frappe.db.rollback()
		frappe.db.after_commit.run()
		self.assertEqual(audit_sink.events, [])

	def test_sink_receives_event_after_commit_with_actor(self):
		with as_user(ADMIN):
			audit.emit_audit(audit.RETENTION_CHANGED, "Compass Settings", "Compass Settings", {"a": 1})
		self.assertEqual(audit_sink.events, [])
		frappe.db.after_commit.run()
		event = audit_sink.events[0]
		self.assertEqual(event.user, ADMIN)
		self.assertEqual(frappe.utils.get_datetime(event.timestamp).isoformat(), event.timestamp)
