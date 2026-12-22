from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.audit import (
	APP_RAG_TOGGLED,
	FIELD_BLOCK_CHANGED,
	RETENTION_CHANGED,
	SETTINGS_CHANGED,
	TOOL_ENABLED_CHANGED,
	settings_events,
)


def snap(**over) -> dict:
	base = {
		"enabled": True,
		"daily_token_limit": 100,
		"retention_days": 90,
		"chat_provider": "",
		"embedding_provider": "",
		"apps": {},
		"summary": set(),
		"blocks": {},
		"overrides": {},
	}
	base.update(over)
	return base


class TestSettingsEvents(UnitTestCase):
	def test_settings_events_one_event_per_changed_block_doctype(self):
		after = snap(blocks={"User": frozenset({"b", "a"}), "Item": frozenset({"z"})})
		events = settings_events(snap(), after)
		self.assertEqual([e.action for e in events], [FIELD_BLOCK_CHANGED] * 2)
		item = next(e for e in events if e.entity_id == "Item")
		self.assertEqual(item.details, {"before": {"blocked": []}, "after": {"blocked": ["z"]}})
		user = next(e for e in events if e.entity_id == "User")
		self.assertEqual(user.details["after"], {"blocked": ["a", "b"]})

	def test_settings_events_app_toggle_missing_row_counts_as_off(self):
		self.assertEqual(settings_events(snap(), snap(apps={"erpnext": False})), [])
		events = settings_events(snap(), snap(apps={"erpnext": True}))
		self.assertEqual([e.action for e in events], [APP_RAG_TOGGLED])
		self.assertEqual(events[0].details, {"rag_enabled": True})

	def test_settings_events_override_removed_reports_none(self):
		events = settings_events(snap(overrides={"skill:x:y": True}), snap())
		self.assertEqual(events[0].action, TOOL_ENABLED_CHANGED)
		self.assertEqual(events[0].details, {"enabled": None, "kind": "skill"})

	def test_settings_events_audit_retention_change_is_reported(self):
		events = settings_events(snap(audit_retention_days=365), snap(audit_retention_days=30))
		self.assertEqual([e.action for e in events], [RETENTION_CHANGED])
		self.assertEqual(events[0].details, {"audit_retention_days": 30})

	def test_settings_events_write_switch_is_reported_both_ways(self):
		off, on = snap(write_actions_enabled=False), snap(write_actions_enabled=True)
		for before, after, value in ((off, on, True), (on, off, False)):
			events = settings_events(before, after)
			self.assertEqual([e.action for e in events], [SETTINGS_CHANGED])
			self.assertEqual(events[0].details, {"write_actions_enabled": value})

	def test_settings_events_unchanged_snapshot_yields_nothing(self):
		same = snap(apps={"a": True}, blocks={"User": frozenset({"a"})}, overrides={"tool:a:b": False})
		self.assertEqual(settings_events(same, dict(same)), [])
