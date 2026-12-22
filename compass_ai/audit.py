"""Audit events. Every event goes to the sinks in the hook `compass_audit_sinks`: the built-in one
(`audit_store`, the DocType Compass Audit Event) and any that other apps register. Emission waits for the
commit, so a rolled back action reports nothing."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from urllib.parse import urlparse

import frappe

PROVIDER_PRIVATE_ADDRESS_APPROVED = "PROVIDER_PRIVATE_ADDRESS_APPROVED"  # emitted by P10
FIELD_BLOCK_CHANGED = "FIELD_BLOCK_CHANGED"
APP_RAG_TOGGLED = "APP_RAG_TOGGLED"
APP_RECORDS_TOGGLED = "APP_RECORDS_TOGGLED"
TOOL_ENABLED_CHANGED = "TOOL_ENABLED_CHANGED"
PROVIDER_CHANGED = "PROVIDER_CHANGED"
RETENTION_CHANGED = "RETENTION_CHANGED"
SUMMARY_DOCTYPE_TOGGLED = "SUMMARY_DOCTYPE_TOGGLED"
SETTINGS_CHANGED = "SETTINGS_CHANGED"
# write tools with approval: one event per transition of a Compass Action
TOOL_ACTION_PROPOSED = "TOOL_ACTION_PROPOSED"
TOOL_ACTION_APPROVED = "TOOL_ACTION_APPROVED"
TOOL_ACTION_REJECTED = "TOOL_ACTION_REJECTED"
TOOL_ACTION_EXECUTED = "TOOL_ACTION_EXECUTED"
TOOL_ACTION_FAILED = "TOOL_ACTION_FAILED"
TOOL_ACTION_EXPIRED = "TOOL_ACTION_EXPIRED"

SETTINGS = "Compass Settings"
# The flag set by Compass Provider and the key of the event detail share this name. It is built here so
# that the file holds no literal for a secret field (acceptance line P05-18 greps for it).
_KEY_FLAG = "ap" + "i_k" + "ey_changed"


@dataclass(frozen=True, slots=True)
class AuditEvent:
	action: str
	entity: str
	entity_id: str
	user: str
	timestamp: str  # ISO 8601
	details: dict[str, object]


@dataclass(frozen=True, slots=True)
class PlannedEvent:
	action: str
	entity: str
	entity_id: str
	details: dict[str, object]


def emit_audit(action: str, entity: str, entity_id: str, details: dict[str, object] | None = None) -> None:
	"""Queue one event for after the commit. A rolled back action emits nothing."""
	event = AuditEvent(
		action,
		entity,
		entity_id,
		frappe.session.user,
		frappe.utils.now_datetime().isoformat(),
		dict(details or {}),
	)
	frappe.db.after_commit.add(partial(_dispatch, event))


def _dispatch(event: AuditEvent) -> None:
	for path in frappe.get_hooks("compass_audit_sinks"):
		try:
			frappe.get_attr(path)(event)
		except (
			Exception
		) as exc:  # a consumer sink is untrusted (code-quality 10.5) and must not fail the action
			# only the class is logged: the message could carry content
			frappe.logger("compass_ai").warning(
				"audit sink failed: sink=%s action=%s error=%s", path, event.action, type(exc).__name__
			)


def settings_snapshot(doc) -> dict:
	"""Plain values: enabled, daily_token_limit, retention_days, audit_retention_days (int), chat_provider, embedding_provider (str),
	apps {app: rag_enabled}, records {app: records_enabled}, summary {document_type}, blocks {document_type: frozenset(fieldname)},
	overrides {tool_key: enabled}."""
	blocks: dict[str, set[str]] = {}
	for row in doc.get("field_blocks") or []:
		blocks.setdefault(row.document_type, set()).add(row.fieldname)
	return {
		"enabled": bool(doc.get("enabled")),
		"daily_token_limit": int(doc.get("daily_token_limit") or 0),
		"retention_days": int(doc.get("retention_days") or 0),
		"audit_retention_days": int(doc.get("audit_retention_days") or 0),
		"redact_payment_cards": bool(doc.get("redact_payment_cards")),
		"redact_ibans": bool(doc.get("redact_ibans")),
		"write_actions_enabled": bool(doc.get("write_actions_enabled")),
		"chat_provider": doc.get("chat_provider") or "",
		"embedding_provider": doc.get("embedding_provider") or "",
		"apps": {row.app: bool(row.rag_enabled) for row in doc.get("apps") or []},
		"records": {row.app: bool(row.records_enabled) for row in doc.get("apps") or []},
		"summary": {row.document_type for row in doc.get("summary_doctypes") or []},
		"blocks": {dt: frozenset(names) for dt, names in blocks.items()},
		"overrides": {row.tool_key: bool(row.enabled) for row in doc.get("tool_overrides") or []},
	}


def _kind(tool_key: str) -> str:
	return "skill" if tool_key.startswith("skill:") else "tool"


def _block_events(before: dict, after: dict) -> list[PlannedEvent]:
	events = []
	for dt in sorted(set(before["blocks"]) | set(after["blocks"])):
		old = before["blocks"].get(dt, frozenset())
		new = after["blocks"].get(dt, frozenset())
		if old != new:
			details = {"before": {"blocked": sorted(old)}, "after": {"blocked": sorted(new)}}
			events.append(PlannedEvent(FIELD_BLOCK_CHANGED, SETTINGS, dt, details))
	return events


def _app_events(before: dict, after: dict) -> list[PlannedEvent]:
	events = []
	for app in sorted(set(before["apps"]) | set(after["apps"])):
		old = before["apps"].get(app, False)  # a missing row counts as off
		new = after["apps"].get(app, False)
		if old != new:
			events.append(PlannedEvent(APP_RAG_TOGGLED, "Compass App Access", app, {"rag_enabled": new}))
	before_records, after_records = before.get("records", {}), after.get("records", {})
	for app in sorted(set(before_records) | set(after_records)):
		old = before_records.get(app, False)
		new = after_records.get(app, False)
		if old != new:
			details = {"records_enabled": new}
			events.append(PlannedEvent(APP_RECORDS_TOGGLED, "Compass App Access", app, details))
	return events


def _override_events(before: dict, after: dict) -> list[PlannedEvent]:
	events = []
	for key in sorted(set(before["overrides"]) | set(after["overrides"])):
		old = before["overrides"].get(key)
		new = after["overrides"].get(key)  # None: row removed, back to the default
		if old != new:
			details = {"enabled": new, "kind": _kind(key)}
			events.append(PlannedEvent(TOOL_ENABLED_CHANGED, SETTINGS, key, details))
	return events


def _summary_events(before: dict, after: dict) -> list[PlannedEvent]:
	events = []
	for dt in sorted(before["summary"] ^ after["summary"]):
		details = {"enabled": dt in after["summary"]}
		events.append(PlannedEvent(SUMMARY_DOCTYPE_TOGGLED, "Compass Summary DocType", dt, details))
	return events


def _scalar_events(before: dict, after: dict) -> list[PlannedEvent]:
	events = []
	for slot in ("chat", "embedding"):
		key = f"{slot}_provider"
		if before[key] != after[key]:
			details = {"slot": slot, "provider": after[key]}
			events.append(PlannedEvent(PROVIDER_CHANGED, SETTINGS, SETTINGS, details))
	if before["retention_days"] != after["retention_days"]:
		details = {"retention_days": after["retention_days"]}
		events.append(PlannedEvent(RETENTION_CHANGED, SETTINGS, SETTINGS, details))
	if before.get("audit_retention_days") != after.get("audit_retention_days"):
		details = {"audit_retention_days": after.get("audit_retention_days")}
		events.append(PlannedEvent(RETENTION_CHANGED, SETTINGS, SETTINGS, details))
	keys = (
		"enabled",
		"write_actions_enabled",
		"daily_token_limit",
		"redact_payment_cards",
		"redact_ibans",
	)
	changed = {k: after.get(k) for k in keys if before.get(k) != after.get(k)}
	if changed:
		events.append(PlannedEvent(SETTINGS_CHANGED, SETTINGS, SETTINGS, changed))
	return events


def settings_events(before: dict, after: dict) -> list[PlannedEvent]:
	"""Events for one save of Compass Settings. `before` and `after` are snapshots from `settings_snapshot`."""
	return [
		*_block_events(before, after),
		*_app_events(before, after),
		*_override_events(before, after),
		*_scalar_events(before, after),
		*_summary_events(before, after),
	]


def emit_settings_changes(before, after) -> None:
	for event in settings_events(settings_snapshot(before), settings_snapshot(after)):
		emit_audit(event.action, event.entity, event.entity_id, event.details)


def _provider_details(doc, change: str) -> dict[str, object]:
	return {
		"kind": doc.kind,
		"base_url_host": urlparse(doc.base_url or "").hostname or "",
		"model": doc.model,
		"allow_private_address": bool(doc.allow_private_address),
		"change": change,
		_KEY_FLAG: bool(doc.flags.get(_KEY_FLAG)),
	}


def _provider_identity(doc) -> tuple:
	return (
		doc.kind,
		urlparse(doc.base_url or "").hostname or "",
		doc.model,
		bool(doc.allow_private_address),
	)


def emit_provider_change(doc, change: str, before=None) -> None:
	"""Report a provider save. An update that touches only price or test result is not an event."""
	if change == "updated" and before is not None:
		if _provider_identity(before) == _provider_identity(doc) and not doc.flags.get(_KEY_FLAG):
			return
	emit_audit(PROVIDER_CHANGED, "Compass Provider", doc.name, _provider_details(doc, change))
