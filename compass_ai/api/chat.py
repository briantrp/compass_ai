"""API-01 to API-06: chat endpoints. Cookie session, role Compass User, every object checked for owner."""

from __future__ import annotations

import dataclasses
import json
from typing import Final, NoReturn

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from compass_ai import providers, usage
from compass_ai.api import guards
from compass_ai.app_access import require_app_records
from compass_ai.boot import build_boot
from compass_ai.chat import page_context, service
from compass_ai.chat.context import can_read_context
from compass_ai.constants import ROLE_ADMIN, ROLE_USER
from compass_ai.exceptions import BudgetExceeded
from compass_ai.rag import retriever

SEND_RATE_LIMIT: Final = 30  # assumption: 30 questions per minute and user
SEND_RATE_WINDOW_S: Final = 60
STOP_KEY_TTL_S: Final = 600
CONVERSATION: Final = "Compass Conversation"
MESSAGE: Final = "Compass Message"
LIST_FIELDS: Final = ["name", "title", "last_message_at", "context_doctype", "context_name"]
MESSAGE_FIELDS: Final = [
	"name", "role", "content", "reasoning", "tool_calls", "sources", "status", "error_kind", "creation",
	"context_doctype", "context_name",
]  # fmt: skip


def _reject(code: str, message: str) -> NoReturn:
	frappe.throw(guards.coded(code, message), frappe.ValidationError)  # 417, short code first


def _forbidden() -> NoReturn:
	frappe.throw(_("Not permitted"), frappe.PermissionError)


def _stop_key(message: str) -> str:
	return f"compass:stop:{message}"


def _set_stop(message: str) -> None:
	# TTL always: a key without expiry would stay for ever
	frappe.cache.set_value(_stop_key(message), 1, expires_in_sec=STOP_KEY_TTL_S)


def _load_json(value: str | None) -> list:
	try:
		data = json.loads(value) if value else []
	except (TypeError, ValueError):
		return []
	return data if isinstance(data, list) else []


def _check_state_and_budget(user: str) -> None:
	state = providers.ai_state()
	if state.kind == "off_no_provider":
		_reject("no_provider", _("No AI provider is set up."))
	if state.kind != "active":
		_reject("ai_off", _("AI is switched off on this site."))
	try:
		usage.check_budget(user)
	except BudgetExceeded:
		_reject("limit_reached", _("The daily limit of this site is reached. Try again tomorrow."))


def _resolve_context(
	user: str, conversation: str | None, context_doctype: str | None, context_name: str | None
) -> tuple[str | None, str | None, str | None]:
	"""Return (conversation, context_doctype, context_name) after the rights checks."""
	if not conversation:
		if context_doctype:
			try:
				require_app_records(context_doctype)
				frappe.has_permission(context_doctype, "read", doc=context_name, user=user, throw=True)
			except (frappe.DoesNotExistError, frappe.PermissionError):
				_forbidden()  # missing and forbidden look the same
		return None, context_doctype or None, context_name or None
	conv = guards.get_owned_conversation(conversation, for_update=True)
	dt, name = conv.get("context_doctype") or None, conv.get("context_name") or None
	if dt and not can_read_context(dt, name, user):
		_reject("context_lost", _("The document context is no longer accessible."))
	return conv.name, dt, name


def _chosen_provider(requested: str | None) -> str | None:
	"""The chat provider of this question: the requested one only if it is active, else the default."""
	active = frappe.get_cached_doc("Compass Settings").chat_provider or None
	return requested if requested and requested == active else active


@frappe.whitelist(methods=["POST"])
@rate_limit(
	key="compass_send",
	limit=SEND_RATE_LIMIT,
	seconds=SEND_RATE_WINDOW_S,
	methods=["POST"],
	ip_based=False,
	user_based=True,
)
def send_message(
	text: str,
	conversation: str | None = None,
	context_doctype: str | None = None,
	context_name: str | None = None,
	context: str | dict | None = None,
	provider: str | None = None,
) -> dict:
	guards.require_session()
	guards.require_role(ROLE_USER)
	user = frappe.session.user
	text = (text or "").strip()
	if not text:
		_reject("empty", _("Write a question first."))
	if len(text) > guards.MAX_MESSAGE_CHARS:
		_reject("too_long", _("The question is too long."))
	_check_state_and_budget(user)
	conv, dt, name = _resolve_context(user, conversation, context_doctype, context_name)
	try:
		page_ref = page_context.parse(context)
	except page_context.InvalidPageContext:
		_reject("invalid_context", _("The page context is not valid."))
	status = page_context.check(page_ref, user)
	# nothing is stored unless the user may read it today; the job checks again
	page = (page_ref.doctype, page_ref.name) if page_ref and status == "ok" else None
	chosen = _chosen_provider(provider)
	turn = service.start_turn(
		user, text, conversation=conv, context_doctype=dt, context_name=name, page_context=page
	)
	result = {
		"conversation": turn.conversation,
		"user_message": turn.user_message,
		"assistant_message": turn.assistant_message,
		"job_id": turn.job_id,
		"provider": chosen,
		"context_status": status,
		"context": {"doctype": page[0], "name": page[1]} if page else None,
	}
	if turn.redacted:
		result["redacted"] = list(turn.redacted)  # kinds only, so a client can say so
	return result


@frappe.whitelist(methods=["POST"])
def confirm_tool(message: str, call_id: str, approve: bool | int | str = False) -> dict:
	"""Answer of the user to a tool that asked for confirmation (Allow or Deny).

	No tool asks yet (Phase 1 has read tools only), so this always refuses clearly. The permission
	check comes first: a foreign message gives PermissionError, never a hint about its state.
	"""
	guards.require_session()
	guards.require_role(ROLE_USER)
	guards.get_owned_message(message)
	_reject("no_confirmation", _("No tools need confirmation yet."))


@frappe.whitelist(methods=["POST"])
def stop(message: str) -> dict:
	guards.require_session()
	guards.require_role(ROLE_USER)
	msg = guards.get_owned_message(message)
	if msg.status == "running":
		_set_stop(msg.name)
		return {"status": "stopping"}
	return {"status": msg.status}


@frappe.whitelist(methods=["GET"])
def list_conversations(start: int = 0, page_length: int = 20) -> dict:
	guards.require_session()
	guards.require_role(ROLE_USER)
	user = frappe.session.user
	offset, limit = guards.clamp_page(start, page_length, 20, guards.MAX_PAGE_LENGTH)
	rows = frappe.get_list(
		CONVERSATION,
		fields=LIST_FIELDS,
		filters={"owner": user},  # explicit: Administrator would otherwise see all
		order_by="last_message_at desc, name desc",  # name is the tie-breaker for page two
		limit=limit + 1,
		start=offset,
	)
	memo: dict[tuple[str, str], bool] = {}
	items = []
	for row in rows[:limit]:
		accessible = can_read_context(row.context_doctype, row.context_name, user, memo)
		items.append(
			{
				**row,
				"context_accessible": accessible,
				"context_name": row.context_name if accessible else None,
			}
		)
	return {"items": items, "start": offset, "page_length": limit, "has_more": len(rows) > limit}


def _source_list(user: str, raw: str | None) -> list[dict]:
	sources = _load_json(raw)
	checked = retriever.revalidate_sources(user, sources)
	out = []
	for i, (src, res) in enumerate(zip(sources, checked, strict=False), start=1):
		n = src.get("n", i) if isinstance(src, dict) else i
		if res.get("accessible") is False:
			out.append({"n": n, "accessible": False})  # no name, no title
		else:
			out.append({"n": n, **res})
	return out


@frappe.whitelist(methods=["GET"])
def get_messages(conversation: str, start: int = 0, page_length: int = 50) -> dict:
	guards.require_session()
	guards.require_role(ROLE_USER)
	user = frappe.session.user
	conv = guards.get_owned_conversation(conversation)
	offset, limit = guards.clamp_page(start, page_length, 50, guards.MAX_MESSAGE_PAGE)
	rows = frappe.get_list(
		MESSAGE,
		filters={"conversation": conv.name},
		fields=MESSAGE_FIELDS,
		order_by="creation desc, name desc",
		limit=limit + 1,
		start=offset,
	)
	memo: dict[tuple[str, str], bool] = {}
	items = []
	for row in rows[:limit]:
		accessible = can_read_context(row.context_doctype, row.context_name, user, memo)
		items.append(
			{
				**row,
				"reasoning": row.reasoning or "",
				"tool_calls": _load_json(row.tool_calls),
				"sources": _source_list(user, row.sources),
				"context_accessible": accessible,
				"context_doctype": (row.context_doctype or None) if accessible else None,
				"context_name": row.context_name if accessible else None,
			}
		)
	return {"items": items, "start": offset, "page_length": limit, "has_more": len(rows) > limit}


@frappe.whitelist(methods=["POST"])
def delete_conversation(conversation: str) -> dict:
	guards.require_session()
	guards.require_role(ROLE_USER)
	conv = guards.get_owned_conversation(conversation, for_update=True)
	running = frappe.get_list(MESSAGE, filters={"conversation": conv.name, "status": "running"}, pluck="name")
	for name in running:
		_set_stop(name)  # the job ends at the next check
	frappe.delete_doc(CONVERSATION, conv.name)
	return {"deleted": True}


@frappe.whitelist(methods=["GET"])
def boot() -> dict:
	guards.require_session()
	try:
		guards.require_role(ROLE_USER)
	except frappe.PermissionError:
		guards.require_role(ROLE_ADMIN)  # Administrator passes both
	return dataclasses.asdict(build_boot(frappe.session.user))
