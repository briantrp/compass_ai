"""Scheduled agents. Cookie session; every object is checked for its owner.

Reading and deleting own agents needs Compass User, saving and running needs Compass Agent Builder."""

from __future__ import annotations

import builtins
import json

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from compass_ai import providers
from compass_ai.agents import common, runs
from compass_ai.agents.eligibility import stop_reason
from compass_ai.api import guards
from compass_ai.constants import ROLE_AGENT_BUILDER, ROLE_USER
from compass_ai.rag import retriever
from compass_ai.tools import registry

RUN_RATE_LIMIT = 10  # per minute and user: every run costs model calls
AGENT_FIELDS = [
	"name", "title", "schedule", "enabled", "next_run_on", "last_run_on", "stopped_reason", "modified",
]  # fmt: skip
RUN_FIELDS = [
	"name", "agent", "status", "error", "steps", "tokens_in", "tokens_out", "creation", "started_on",
	"finished_on",
]  # fmt: skip
ACTION_FIELDS = ["name", "tool", "status", "reference_doctype", "reference_name"]


def _enter(role: str = ROLE_USER) -> str:
	guards.require_session()
	guards.require_role(role)
	return frappe.session.user


def _owned(doctype: str, name: str, for_update: bool = False):
	# same error for missing and foreign
	return guards._get_owned(doctype, name, for_update)


def _agent_dict(doc) -> dict:
	out = {field: doc.get(field) for field in AGENT_FIELDS}
	out["instructions"] = doc.instructions
	out["tools"] = [row.tool_name for row in doc.tools]
	return out


def _last_status(agent: str) -> str | None:
	rows = frappe.get_list(
		common.RUN, filters={"agent": agent}, pluck="status", order_by="creation desc", limit=1
	)
	return rows[0] if rows else None


@frappe.whitelist(methods=["GET"])
def list_tools() -> dict:
	"""The tools an agent of this user would be offered today: on, not denied, writes only if on."""
	user = _enter(ROLE_AGENT_BUILDER)
	specs = registry.offered(providers.rag_state() == "on", user)
	items = [{"name": s.name, "description": s.description, "read_only": s.read_only} for s in specs]
	return {"items": sorted(items, key=lambda item: item["name"])}


@frappe.whitelist(methods=["GET"])
def list_agents(start: int = 0, page_length: int = 20) -> dict:
	user = _enter()
	offset, limit = guards.clamp_page(start, page_length, 20, guards.MAX_PAGE_LENGTH)
	rows = frappe.get_list(
		common.AGENT,
		fields=AGENT_FIELDS,
		filters={"owner": user},  # explicit: Administrator would otherwise see all
		order_by="title asc, name asc",
		start=offset,
		limit=limit + 1,
	)
	items = [{**row, "last_status": _last_status(row.name)} for row in rows[:limit]]
	return {"items": items, "start": offset, "page_length": limit, "has_more": len(rows) > limit}


@frappe.whitelist(methods=["GET"])
def get_agent(name: str) -> dict:
	_enter()
	return _agent_dict(_owned(common.AGENT, name))


def _tool_rows(tools: builtins.list | str) -> builtins.list[dict]:
	try:
		names = json.loads(tools) if isinstance(tools, str) else tools
	except ValueError:
		names = None
	if not isinstance(names, builtins.list) or not all(isinstance(n, str) and n for n in names):
		frappe.throw(_("The tools must be a list of tool names."))
	return [{"tool_name": n} for n in names]


@frappe.whitelist(methods=["POST"])
def save(
	name: str | None = None,
	title: str | None = None,
	instructions: str | None = None,
	tools: builtins.list | str | None = None,
	schedule: str | None = None,
	enabled: bool | int | str | None = None,
) -> dict:
	"""Create (without `name`) or change an agent. A parameter that is left out stays as it is."""
	_enter(ROLE_AGENT_BUILDER)
	doc = _owned(common.AGENT, name, for_update=True) if name else frappe.new_doc(common.AGENT)
	given = {"title": title, "instructions": instructions, "schedule": schedule}
	doc.update({field: value for field, value in given.items() if value is not None})
	if tools is not None:
		doc.set("tools", _tool_rows(tools))
	if enabled is not None:
		doc.enabled = 1 if frappe.utils.sbool(enabled) in (True, 1) else 0
	doc.save() if name else doc.insert()
	return _agent_dict(doc)


@frappe.whitelist(methods=["POST"])
def delete_agent(name: str) -> dict:
	_enter()
	doc = _owned(common.AGENT, name, for_update=True)
	frappe.delete_doc(common.AGENT, doc.name)
	return {"deleted": True}


@frappe.whitelist(methods=["POST"])
@rate_limit(
	key="compass_agent_run",
	limit=RUN_RATE_LIMIT,
	seconds=60,
	methods=["POST"],
	ip_based=False,
	user_based=True,
)
def run_now(name: str) -> dict:
	"""Queue a run at once. Works for a switched off agent too, so that it can be tried first."""
	user = _enter(ROLE_AGENT_BUILDER)
	doc = _owned(common.AGENT, name)
	if stop_reason(user):
		frappe.throw(_("You may not run agents."), frappe.PermissionError)
	run = runs.create_run(doc.name)
	if run is None:
		frappe.throw(guards.coded("run_active", _("A run of this agent is not finished yet.")))
	return {"run": run, "status": common.QUEUED}


@frappe.whitelist(methods=["GET"])
def list_runs(agent: str, start: int = 0, page_length: int = 20) -> dict:
	_enter()
	doc = _owned(common.AGENT, agent)
	offset, limit = guards.clamp_page(start, page_length, 20, guards.MAX_PAGE_LENGTH)
	rows = frappe.get_list(
		common.RUN,
		fields=RUN_FIELDS,
		filters={"agent": doc.name},
		order_by="creation desc, name desc",
		start=offset,
		limit=limit + 1,
	)
	return {"items": rows[:limit], "start": offset, "page_length": limit, "has_more": len(rows) > limit}


def _sources(user: str, raw: str | None) -> builtins.list[dict]:
	"""Checked again on every read: a right may have been withdrawn since the run."""
	sources = json.loads(raw) if raw else []
	out = []
	for src, res in zip(sources, retriever.revalidate_sources(user, sources), strict=False):
		hidden = res.get("accessible") is False
		out.append({"n": src["n"], "accessible": False} if hidden else {"n": src["n"], **res})
	return out


@frappe.whitelist(methods=["GET"])
def get_run(name: str) -> dict:
	user = _enter()
	doc = _owned(common.RUN, name)
	actions = frappe.get_list(
		common.ACTION,
		fields=ACTION_FIELDS,
		filters={"agent_run": doc.name, "owner": user},
		order_by="creation asc",
		limit=100,
	)
	return {
		**{field: doc.get(field) for field in RUN_FIELDS},
		"result": doc.result or "",
		"tool_log": json.loads(doc.tool_log) if doc.tool_log else [],
		"sources": _sources(user, doc.sources),
		"actions": actions,
	}


# The endpoint names of the contract. `list` hides the builtin in this module: write `builtins.list` above.
list = list_agents
get = get_agent
delete = delete_agent
