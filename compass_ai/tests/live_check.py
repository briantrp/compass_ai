"""Manual check with the real model, not part of the automatic tests.

bench --site dev.localhost execute compass_ai.tests.live_check.run

Sends a few questions through the normal send_message path as Administrator, waits for the background
job, prints the tools in the order Kai called them and the answer, then deletes the conversations it
made. It changes no setting. The provider key is never read or printed."""

from __future__ import annotations

import json
import time

import frappe

QUESTIONS = (
	"wie viele Kunden gibt es",
	"Umsatz im Dezember pro Kunde",
	"welche Lizenzen sind aktiv",
)
WAIT_S = 180
PREVIEW_CHARS = 700


def _wait(message: str) -> frappe._dict:
	deadline = time.monotonic() + WAIT_S
	while time.monotonic() < deadline:
		frappe.db.rollback()  # see the commit of the worker
		row = frappe.db.get_value(
			"Compass Message",
			message,
			["status", "content", "tool_calls", "tokens_in", "tokens_out", "error_kind"],
			as_dict=True,
		)
		if row.status != "running":
			return row
		time.sleep(2)
	return frappe._dict(
		status="timeout", content="", tool_calls="[]", tokens_in=0, tokens_out=0, error_kind=""
	)


def run() -> None:
	from compass_ai import providers
	from compass_ai.api import chat

	frappe.set_user("Administrator")
	print("ai_state:", providers.ai_state().kind)
	apps = {
		r.app: bool(r.records_enabled) for r in frappe.get_cached_doc("Compass Settings").get("apps") or []
	}
	print("records switch per app:", apps)
	for question in QUESTIONS:
		sent = chat.send_message(question)
		frappe.db.commit()
		row = _wait(sent["assistant_message"])
		calls = json.loads(row.tool_calls or "[]")
		print("\n== " + question)
		print("status:", row.status, row.error_kind or "")
		print("tools:", [f"{c['name']}({c['status']})" for c in calls])
		print("tokens in/out:", row.tokens_in, row.tokens_out)
		print((row.content or "")[:PREVIEW_CHARS])
		frappe.delete_doc("Compass Conversation", sent["conversation"], force=True, ignore_permissions=True)
		frappe.db.commit()
