"""Stand-in consumer app `fake` for the permission suite: one read tool and three policies.
`compass_tools` entries are what a consumer's hooks.py would name (the tests patch the hook reader)."""

from __future__ import annotations

import frappe

from compass_ai.tests.perm_support import PROBE

PATH = "compass_ai.tests.perm_consumer."
TOOL_KEY = "tool:fake:fake_search"


def fake_tools() -> list[dict]:
	return [
		{
			"name": "fake_search",
			"description": "Find probe documents by name.",
			"parameters": {
				"type": "object",
				"properties": {"name": {"type": "string", "maxLength": 140}},
				"additionalProperties": False,
			},
			"read_only": True,
			"handler": PATH + "fake_search",
		}
	]


def fake_search(ctx, args: dict) -> dict:
	"""A consumer tool that reads the honest way: get_list as the session user."""
	rows = frappe.get_list(PROBE, fields=["name", "title"], filters={"name": args.get("name", "")})
	return {"ok": True, "data": {"rows": rows}, "sources": []}


def policy_deny(user: str, tool: str, args: dict) -> str:
	return "deny"


def policy_ask(user: str, tool: str, args: dict) -> str:
	return "ask"


def policy_raises(user: str, tool: str, args: dict) -> str:
	raise RuntimeError("policy broke")
