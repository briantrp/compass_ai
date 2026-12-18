"""Readers for the hooks of consumer apps: tools, tool policies and prompt contributions.
A consumer is untrusted code (code-quality 10.5): every call is guarded and a broken entry is skipped."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

import frappe

from compass_ai.constants import CONTRIBUTION_MAX_CHARS
from compass_ai.types import ToolSpec

CONTRIBUTIONS_TOTAL_MAX_CHARS = 6_000
TOOL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")
TOOL_KEYS = frozenset({"name", "description", "parameters", "read_only", "handler"})

Verdict = Literal["allow", "deny", "ask"]


def _log(what: str, path: str, exc: Exception | None = None) -> None:
	# only the class is logged: the message of foreign code could carry content
	frappe.logger("compass_ai").warning(
		"hook skipped: %s path=%s error=%s", what, path, type(exc).__name__ if exc else "-"
	)


def iter_hook_entries(hook: str) -> Iterator[tuple[str, str]]:
	"""Yield (app, dotted path) for each string entry of `hook` in every installed app."""
	for app in frappe.get_installed_apps():
		for path in frappe.get_hooks(hook, app_name=app) or []:
			if isinstance(path, str):
				yield app, path


def _spec_from_dict(app: str, raw: object) -> ToolSpec | None:
	if not isinstance(raw, dict) or not TOOL_KEYS <= raw.keys():
		return None
	name, handler = raw["name"], raw["handler"]
	if not (isinstance(name, str) and TOOL_NAME_RE.match(name) and isinstance(handler, str)):
		return None
	if not name.startswith(app.replace("-", "_") + "_"):
		return None
	if not (isinstance(raw["description"], str) and isinstance(raw["parameters"], dict)):
		return None
	if not isinstance(raw["read_only"], bool):
		return None
	return ToolSpec(
		name=name,
		description=raw["description"],
		parameters=raw["parameters"],
		handler=handler,
		read_only=raw["read_only"],
		origin="hook",
		app=app,
		kind="tool",
	)


def load_hook_tools() -> tuple[ToolSpec, ...]:
	specs: dict[str, ToolSpec] = {}
	for app, path in iter_hook_entries("compass_tools"):
		try:
			entries = frappe.get_attr(path)()
		except Exception as exc:  # consumer code, see module docstring
			_log("compass_tools", path, exc)
			continue
		if not isinstance(entries, list | tuple):
			_log("compass_tools not a list", path)
			continue
		for raw in entries:
			spec = _spec_from_dict(app, raw)
			if spec is None:
				_log("compass_tools bad entry", path)
			elif spec.name in specs:
				_log("compass_tools duplicate " + spec.name, path)
			else:
				specs[spec.name] = spec
	return tuple(specs.values())


def run_policies(user: str, tool: str, args: dict) -> Verdict:
	"""Every policy is asked. A policy can only narrow: any value but allow, or an error, is deny
	unless it is ask (which Phase 1 treats as deny too). The strictest answer wins."""
	result: Verdict = "allow"
	for _app, path in iter_hook_entries("compass_tool_policies"):
		try:
			verdict = frappe.get_attr(path)(user, tool, args)
		except Exception as exc:  # consumer code, see module docstring
			_log("compass_tool_policies", path, exc)
			return "deny"
		if verdict == "ask":
			result = "ask"
		elif verdict != "allow":
			return "deny"
	return result


def prompt_contributions(user: str) -> tuple[str, ...]:
	out: list[str] = []
	total = 0
	for _app, path in iter_hook_entries("compass_prompt_contributions"):
		try:
			text = frappe.get_attr(path)(user)
		except Exception as exc:  # consumer code, see module docstring
			_log("compass_prompt_contributions", path, exc)
			continue
		if not isinstance(text, str) or not text.strip():
			continue
		text = text.strip()[:CONTRIBUTION_MAX_CHARS]
		room = CONTRIBUTIONS_TOTAL_MAX_CHARS - total
		if room <= 0:
			break
		text = text[:room]
		out.append(text)
		total += len(text)
	return tuple(out)


@dataclass(frozen=True, slots=True)
class KnowledgeSource:
	app: str
	doctypes: tuple[str, ...]
	attachments: bool


def _source_from(app: str, raw: object) -> KnowledgeSource | None:
	if not isinstance(raw, dict) or not isinstance(raw.get("doctypes"), list | tuple):
		return None
	doctypes = tuple(raw["doctypes"])
	attachments = raw.get("attachments", False)
	if not all(isinstance(d, str) and d for d in doctypes) or not isinstance(attachments, bool):
		return None
	return KnowledgeSource(app=app, doctypes=doctypes, attachments=attachments)


def knowledge_sources() -> list[KnowledgeSource]:
	"""One entry per app (the first valid one wins). Foreign code: a broken entry is skipped and logged."""
	found: dict[str, KnowledgeSource] = {}
	for app, path in iter_hook_entries("compass_knowledge_sources"):
		try:
			raw = frappe.get_attr(path)()
		except Exception as exc:  # consumer code, see module docstring
			_log("compass_knowledge_sources", path, exc)
			continue
		source = _source_from(app, raw)
		if source is None:
			_log("compass_knowledge_sources bad entry", path)
		elif app not in found:
			found[app] = source
	return list(found.values())
