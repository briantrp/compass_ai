"""The one place where a model's tool call is checked and run (design 5.3).
Order is the contract: known, on, not denied, write switch, arguments, policy, call counter, handler,
bounds. A tool that changes data is never run here: the call becomes a proposal a person approves."""

from __future__ import annotations

import copy
import dataclasses
import re
from collections.abc import Iterable, Sequence

import frappe
from frappe import _

from compass_ai.constants import CACHE_CATALOG, CACHE_CATALOG_TTL_S, MAX_TOOL_CALLS_PER_TURN
from compass_ai.extensions import load_hook_tools, run_policies
from compass_ai.guardrails import redact_data
from compass_ai.redaction_options import current_options
from compass_ai.restrictions import denied_tools
from compass_ai.tools.bounds import bound_result
from compass_ai.tools.builtin import BUILTIN_TOOLS
from compass_ai.tools.schema import ToolArgError, parse_arguments
from compass_ai.tools.write_tools import WRITE_TOOL_NAMES, WRITE_TOOLS
from compass_ai.types import ToolContext, ToolResult, ToolSpec

RAG_TOOL_NAME = "search_knowledge"
HANDLER_KEYS = frozenset({"ok", "data", "error_code", "sources"})
CODE_RE = re.compile(r"^[a-z_]{1,40}$")

# Fixed English text for the model, never shown in the UI (the UI translates the code).
ERROR_TEXTS = {
	"unknown_tool": "No such tool.",
	"tool_disabled": "This tool is switched off.",
	"unsupported": "This tool changes data and is not supported.",
	"invalid_arguments": "The arguments are invalid: {field}.",
	"policy_denied": "A policy refused this call.",
	"tool_limit": "Too many tool calls in this answer. Answer with what you have.",
	"not_found_or_denied": "Not found or not permitted.",
	"tool_failed": "The tool failed.",
	"field_not_available": "A requested field is not available.",
	"redacted_value": "The proposal holds a redaction placeholder. The user has to make this change themselves.",
	"submitted": "This document is submitted or cancelled and cannot be changed.",
	"would_not_save": "The document would not save, nothing was proposed. Required and empty: {field}. "
	"Look the values up and call again, or ask the user.",
	"report_failed": "The report did not run. It may need filters such as company, from_date and to_date.",
}

__all__ = ["bound_result", "call", "catalog", "offered", "validate_overrides"]


def _err(code: str, field: str = "") -> ToolResult:
	return ToolResult(False, ERROR_TEXTS[code].format(field=field), code)


def _cache_key() -> str:
	return CACHE_CATALOG.format(site=frappe.local.site)


def catalog() -> dict[str, ToolSpec]:
	"""Name to spec for kind tool. Only specs are cached, never the on/off state."""
	cached = frappe.cache.get_value(_cache_key())
	if cached:
		return {d["name"]: ToolSpec(**d) for d in cached}
	specs: dict[str, ToolSpec] = {}
	for spec in (*BUILTIN_TOOLS, *WRITE_TOOLS, *load_hook_tools()):
		if spec.name in specs:
			frappe.logger("compass_ai").warning("duplicate tool name skipped: %s", spec.name)
			continue
		specs[spec.name] = spec
	frappe.cache.set_value(
		_cache_key(), [dataclasses.asdict(s) for s in specs.values()], expires_in_sec=CACHE_CATALOG_TTL_S
	)
	return specs


def clear_catalog_cache() -> None:
	frappe.cache.delete_value(_cache_key())


def overrides() -> dict[str, bool]:
	doc = frappe.get_cached_doc("Compass Settings")
	return {row.tool_key: bool(row.enabled) for row in doc.get("tool_overrides") or []}


def default_enabled(spec: ToolSpec) -> bool:
	if spec.kind == "skill":
		return spec.app == "manual"
	return spec.origin == "compass"


def is_enabled(spec: ToolSpec, rows: dict[str, bool] | None = None) -> bool:
	rows = overrides() if rows is None else rows
	return rows.get(spec.key, default_enabled(spec))


def is_supported(spec: ToolSpec) -> bool:
	"""Read tools, and the write tools of Compass. Other apps cannot register tools that change data."""
	return spec.read_only or (spec.origin == "compass" and spec.name in WRITE_TOOL_NAMES)


def writes_enabled() -> bool:
	"""The global switch for tools that change data, off after install."""
	doc = frappe.get_cached_doc("Compass Settings")
	return bool(doc.get("enabled") and doc.get("write_actions_enabled"))


def offered(rag_on: bool, user: str = "") -> tuple[ToolSpec, ...]:
	rows = overrides()
	denied = denied_tools(user or frappe.session.user)
	writes = writes_enabled()
	return tuple(
		s
		for s in catalog().values()
		if s.name not in denied
		and is_enabled(s, rows)
		and (s.read_only or (writes and is_supported(s)))
		and (rag_on or s.name != RAG_TOOL_NAME)
	)


def tool_schemas(specs: Sequence[ToolSpec]) -> tuple[dict, ...]:
	return tuple(
		{
			"type": "function",
			"function": {"name": s.name, "description": s.description, "parameters": s.parameters},
		}
		for s in specs
	)


def validate_overrides(rows: Iterable[tuple[str, bool]]) -> None:
	"""An unsupported tool can never be switched on (only the registry knows read_only)."""
	by_key = {s.key: s for s in catalog().values()}
	for key, enabled in rows:
		spec = by_key.get(key)
		if enabled and spec is not None and not is_supported(spec):
			frappe.throw(_("Tool {0} changes data and cannot be switched on.").format(spec.name))


def call(name: str, raw_args: str, ctx: ToolContext) -> ToolResult:
	spec = catalog().get(name)
	if spec is None:
		return _err("unknown_tool")
	if not is_enabled(spec):
		return _err("tool_disabled")
	if spec.name in denied_tools(ctx.user):
		return _err("policy_denied")
	if not spec.read_only and (refused := _refuse_write(spec, ctx)):
		return refused
	try:
		args = parse_arguments(raw_args, spec.parameters)
	except ToolArgError as exc:
		return _err("invalid_arguments", exc.field)
	if run_policies(ctx.user, spec.name, copy.deepcopy(args)) != "allow":
		return _err("policy_denied")  # ask counts as deny in Phase 1
	if ctx.sources.next_call() > MAX_TOOL_CALLS_PER_TURN:
		return _err("tool_limit")
	if not spec.read_only:
		return _propose(spec, ctx, args)
	result = _run_handler(spec, ctx, args)
	# redact first: cutting could leave half a secret that no pattern recognises
	return bound_result(dataclasses.replace(result, data=redact_data(result.data, current_options())))


def _refuse_write(spec: ToolSpec, ctx: ToolContext) -> ToolResult | None:
	if not is_supported(spec):
		return _err("unsupported")
	if not writes_enabled():
		return _err("tool_disabled")
	# without a chat or an agent run nobody would see the proposal (next steps of a document)
	if not (ctx.conversation or ctx.agent_run):
		return _err("unsupported")
	return None


def _propose(spec: ToolSpec, ctx: ToolContext, args: dict) -> ToolResult:
	from compass_ai.actions import service  # the service checks tools through this module

	if frappe.session.user != ctx.user:
		return _err("not_found_or_denied")
	try:
		return service.propose(spec.name, args, ctx)
	except Exception as exc:  # controllers of other apps run during the check
		frappe.logger("compass_ai").warning("proposal failed: %s %s", spec.name, type(exc).__name__)
		return _err("tool_failed")


def _run_handler(spec: ToolSpec, ctx: ToolContext, args: dict) -> ToolResult:
	if frappe.session.user != ctx.user:
		return _err("not_found_or_denied")
	try:
		handler = frappe.get_attr(spec.handler)
		with frappe.db.read_only():
			ret = handler(ctx, args)
	except (frappe.PermissionError, frappe.DoesNotExistError):
		return _err("not_found_or_denied")
	except ToolArgError as exc:
		return _err("invalid_arguments", exc.field)
	except Exception as exc:  # handler is foreign code at the trust boundary
		# class name only: the message could hold document content
		frappe.logger("compass_ai").warning("tool failed: %s %s", spec.name, type(exc).__name__)
		return _err("tool_failed")
	return _coerce(ret, ctx, spec.name)


def _coerce(ret: object, ctx: ToolContext, name: str) -> ToolResult:
	if not isinstance(ret, dict) or not isinstance(ret.get("ok"), bool) or not set(ret) <= HANDLER_KEYS:
		return _err("tool_failed")
	data, code = ret.get("data"), ret.get("error_code", "")
	if not (data is None or isinstance(data, dict | list | str)):
		return _err("tool_failed")
	if not isinstance(code, str) or (code and not CODE_RE.match(code)):
		return _err("tool_failed")
	refs = []
	for src in ret.get("sources") or []:
		if not (
			isinstance(src, dict)
			and all(isinstance(src.get(k), str) for k in ("doctype", "docname", "label"))
		):
			return _err("tool_failed")
		ref = ctx.sources.add(src["doctype"], src["docname"], src["label"])
		if ref is not None:
			refs.append(ref)
	return ToolResult(ret["ok"], data, code, False, tuple(refs))
