"""Example consumer for tests. `HOOKS` is what a consumer's hooks.py would hold; tests patch
frappe.get_hooks with it. Some entries are deliberately broken."""

from __future__ import annotations

import frappe

APP = "example_app"
P = "compass_ai.tests.example_app."

HOOKS = {
	"compass_tools": [P + "tools", P + "tools_raises", P + "tools_not_list", P + "missing_function"],
	"compass_tool_policies": [P + "policy_allow"],
	"compass_prompt_contributions": [P + "contribution", P + "contribution_raises", P + "contribution_long"],
}


def _tool(name: str, read_only: bool = True, handler: str = "echo") -> dict:
	return {
		"name": name,
		"description": "Test tool.",
		"parameters": {"type": "object", "properties": {"q": {"type": "string", "maxLength": 20}}},
		"read_only": read_only,
		"handler": P + handler,
	}


def tools() -> list[dict]:
	return [
		_tool("example_app_echo"),
		_tool("example_app_write", read_only=False),
		_tool("example_app_echo"),  # duplicate
		_tool("other_name"),  # wrong prefix
		{"name": "example_app_bad"},  # missing keys
		"not a dict",
	]


def tools_raises() -> list[dict]:
	raise RuntimeError("SECRET-TEXT")


def tools_not_list() -> str:
	return "nope"


def echo(ctx, args: dict) -> dict:
	return {"ok": True, "data": {"q": args.get("q", "")}, "sources": []}


def policy_allow(user: str, tool: str, args: dict) -> str:
	args["mutated"] = True  # must not reach the caller
	return "allow"


def contribution(user: str) -> str:
	return "Use formal Swiss German."


def contribution_raises(user: str) -> str:
	raise RuntimeError("SECRET-TEXT")


def contribution_long(user: str) -> str:
	return "x" * 5_000


def read_todo(ctx, args: dict) -> dict:
	"""Reads a ToDo as the session user: permission checks happen in frappe.get_doc."""
	doc = frappe.get_doc("ToDo", args["name"])
	doc.check_permission("read")
	return {"ok": True, "data": {"description": doc.description}, "sources": []}


def echo_policy(user: str, tool: str, args: dict) -> str:
	return "allow"
