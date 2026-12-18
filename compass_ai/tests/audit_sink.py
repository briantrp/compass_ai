"""Test sinks for `compass_audit_sinks`. Never registered in hooks.py."""

from __future__ import annotations

from compass_ai.audit import AuditEvent

events: list[AuditEvent] = []


def collect(event: AuditEvent) -> None:
	events.append(event)


def fail(event: AuditEvent) -> None:
	raise RuntimeError("secret-in-message")


def reset() -> None:
	events.clear()
