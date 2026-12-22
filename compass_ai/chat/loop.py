"""One chat turn as a background job. Loop shape after frappe/flow harness agent loop (E-19).
The turn runs as the owner of the message: no user switch, no permission bypass (PERM-03)."""

from __future__ import annotations

import time

import frappe
from frappe import _

from compass_ai import extensions, field_access, providers, usage
from compass_ai.actions import store as action_store
from compass_ai.chat import context, page_context, prompt, service
from compass_ai.chat.accumulator import Accumulator
from compass_ai.chat.loop_helpers import (
	current_page,
	fallback_counts,
	limit_message,
	refuse_all,
	split_question,
)
from compass_ai.chat.stream import StreamPublisher, summarize_arguments
from compass_ai.chat.turn import Turn
from compass_ai.constants import (
	CACHE_STOP,
	DB_FLUSH_S,
	LOOP_MAX_SECONDS,
	MAX_OUTPUT_TOKENS,
	MAX_STEPS,
	MAX_TOOL_CALLS_PER_STEP,
)
from compass_ai.exceptions import (
	AIOff,
	BudgetExceeded,
	CompassError,
	ContextLost,
	ProviderError,
	StoppedByUser,
)
from compass_ai.guardrails import PLACEHOLDER_PREFIX, redact_messages
from compass_ai.guardrails.stream import redact_events
from compass_ai.llm.cancel import CancelToken
from compass_ai.llm.client import connect
from compass_ai.llm.prompts import new_nonce
from compass_ai.redaction_options import current_options
from compass_ai.skills import loader
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context
from compass_ai.types import ChatMessage, ChatOptions, Reason

CHAT_TEMPERATURE = 0.2
EMPTY_STEP_RETRIES = 1  # per turn


def _stop_requested(message: str) -> bool:
	# use_local_cache=False: frappe.local.cache would remember the first None for the whole job
	return bool(frappe.cache.get_value(CACHE_STOP.format(message=message), use_local_cache=False))


def _raise_if_stopped(message: str) -> None:
	if _stop_requested(message):
		raise StoppedByUser


def _skill_lines() -> tuple[str, ...]:
	return loader.catalog_lines()


def _finish(turn: Turn, status: str, text: str, reason: Reason, error_kind: str = "") -> None:
	sources = [
		{"n": s.n, "doctype": s.doctype, "docname": s.docname, "label": s.label}
		for s in turn.ctx.sources.as_list()
	]
	service.save_final(
		turn.message,
		status=status,
		content=text,
		reasoning=turn.reasoning,
		error_kind=error_kind,
		tokens_in=turn.tokens_in,
		tokens_out=turn.tokens_out,
		tool_calls=turn.tool_log,
		sources=sources,
	)


def run_turn(message: str) -> None:
	owner = frappe.db.get_value("Compass Message", message, "owner")
	if owner is None:
		return  # deleted meanwhile
	if frappe.session.user != owner:
		raise frappe.PermissionError
	msg, conv = service.load_turn(message)
	if msg.status != "running":
		return  # a repeated job (deadlock, timeout) must not answer twice
	frappe.set_user_lang(owner)
	turn = Turn(
		message=message,
		conversation=conv.name,
		owner=owner,
		nonce=new_nonce(),
		ctx=new_tool_context(owner, conv.name, message, field_access.blocks(owner)),
		pub=StreamPublisher(owner, conv.name, message),
		acc=Accumulator(),
		started=time.monotonic(),
		redaction=current_options(),
	)
	turn.pub.start()
	try:
		text, reason = _run(turn, msg, conv)
		if turn.limit_hit:
			turn.pub.notice("tool_limit")
			reason = reason if reason == "step_limit" else "tool_limit"
		_finish(turn, "done", text, reason)
		turn.pub.done(turn.tokens_in, turn.tokens_out, reason, turn.ctx.sources.as_list())
	except StoppedByUser:
		frappe.db.rollback()
		_finish(turn, "stopped", turn.acc.text, "stopped")
		turn.pub.stopped()
	except CompassError as exc:
		frappe.db.rollback()
		if isinstance(exc, ProviderError):
			usage.count_error(turn.provider)
		kind = "limit_reached" if isinstance(exc, BudgetExceeded) else exc.code
		_finish(turn, "error", turn.acc.text, "error", error_kind=kind)
		turn.pub.error(kind)
	except Exception as exc:  # job boundary: nothing may escape as an unrecorded failure
		frappe.db.rollback()
		error_id = frappe.generate_hash(length=8)
		# class name only: the message could hold prompt or document text
		frappe.logger("compass_ai").error("turn failed id=%s error=%s", error_id, type(exc).__name__)
		_finish(turn, "error", turn.acc.text, "error", error_kind="internal")
		turn.pub.error("internal", error_id)
	finally:
		frappe.cache.delete_value(CACHE_STOP.format(message=message))
		# job code: the end event is sent after_commit, so the commit must come last
		frappe.db.commit()


def _run(turn: Turn, msg, conv) -> tuple[str, Reason]:
	owner = turn.owner
	state = providers.ai_state()
	if state.kind != "active":
		raise AIOff(state.kind)
	usage.check_budget(owner)
	try:
		blocks = context.build_context(conv, owner)
	except ContextLost:
		return _("The document context is no longer accessible."), "done"
	page = current_page(turn.pub, msg, conv, owner)
	if page.block and not any(b.doctype == page.block.doctype and b.name == page.block.name for b in blocks):
		blocks = (*blocks, page.block)
	question, history = split_question(service.load_history(conv.name, msg))
	specs = registry.offered(state.rag == "on")
	assembled = prompt.assemble(
		question,
		blocks=blocks,
		history=history,
		contributions=extensions.prompt_contributions(owner),
		skill_lines=_skill_lines(),
		nonce=turn.nonce,
		today=frappe.utils.today(),
		tz=frappe.utils.get_system_timezone(),
		lang=frappe.local.lang,
		page_note=page_context.describe(page.ref) if page.block and page.ref else "",
		tools_offered=bool(specs),
		offered_tools=frozenset(s.name for s in specs),
	)
	if assembled.history_cut:
		turn.pub.notice("context_cut")
	messages, kinds = redact_messages(assembled.messages, turn.redaction)
	turn.redacted.update(kinds)
	if PLACEHOLDER_PREFIX in question:  # redacted when it was stored
		_tell_redacted(turn)
	config = providers.client("chat")
	turn.provider = config.name
	client = connect(config, cancel=CancelToken(poll=lambda: _stop_requested(turn.message)))
	try:
		opts = ChatOptions(
			max_tokens=MAX_OUTPUT_TOKENS, temperature=CHAT_TEMPERATURE, tools=registry.tool_schemas(specs)
		)
		return _steps(turn, client, messages, opts)
	finally:
		client.close()


def _tell_redacted(turn: Turn) -> None:
	"""Once per turn. The event carries no value and no kind."""
	if not turn.redaction_told:
		turn.redaction_told = True
		turn.pub.notice("redacted")


def _steps(turn: Turn, client, messages: list[ChatMessage], opts: ChatOptions) -> tuple[str, Reason]:
	for _step in range(MAX_STEPS):
		_raise_if_stopped(turn.message)
		if time.monotonic() - turn.started > LOOP_MAX_SECONDS:
			return turn.acc.text, "step_limit"
		usage.check_budget(turn.owner)
		turn.acc = acc = Accumulator()
		turn.reasoning_gap = bool(turn.reasoning)
		_stream_step(turn, client, messages, opts)
		if turn.redacted:
			_tell_redacted(turn)
		tin, tout = fallback_counts(messages, acc)
		usage.record(turn.owner, client.provider, tin, tout)
		turn.tokens_in += tin
		turn.tokens_out += tout
		if acc.finish_reason == "length" and acc.calls:
			# cut-off arguments are never executed
			messages.append(acc.as_assistant_message())
			messages.extend(refuse_all(acc, "invalid_arguments"))
			continue
		if not acc.calls:
			if acc.text.strip():
				return acc.text, "done"
			# a model that only thought (or ran out of tokens) must never end as a silent empty answer
			if turn.empty_retries >= EMPTY_STEP_RETRIES:
				raise CompassError("empty_answer")
			turn.empty_retries += 1
			continue
		messages.append(acc.as_assistant_message())
		_run_calls(turn, messages)
	return turn.acc.text or _("I could not finish the answer within the step limit."), "step_limit"


def _stream_step(turn: Turn, client, messages: list[ChatMessage], opts: ChatOptions) -> None:
	events = client.chat_stream(messages, opts)
	for ev in redact_events(events, turn.redaction, turn.redacted):
		turn.acc.add(ev)
		if ev.kind == "reasoning":
			turn.add_reasoning(ev.text)
		turn.pub.add(ev)
		if not turn.pub.due():
			continue
		turn.pub.flush()
		_raise_if_stopped(turn.message)
		now = time.monotonic()
		if now - turn.last_db_flush >= DB_FLUSH_S:
			turn.last_db_flush = now
			service.save_partial(turn.message, turn.acc.text)
			# job code: the partial text must be readable if the worker dies
			frappe.db.commit()
	turn.pub.flush()


def _run_calls(turn: Turn, messages: list[ChatMessage]) -> None:
	for i, call in enumerate(turn.acc.calls):
		if i >= MAX_TOOL_CALLS_PER_STEP:
			messages.append(limit_message(call))  # answered, not run
			turn.limit_hit = True
			continue
		# the registry runs handlers in db.read_only(), which needs a clean transaction
		frappe.db.commit()
		turn.pub.tool_start(call)
		t0 = time.monotonic()
		result = registry.call(call.name, call.arguments, turn.ctx)
		ms = int((time.monotonic() - t0) * 1000)
		if result.error_code == "tool_failed":
			usage.count_tool_error(call.name)
		turn.pub.tool_end(call, result, ms)
		status = "ok" if result.ok else "error"
		entry = {
			"name": call.name,
			"summary": summarize_arguments(call.arguments),
			"status": status,
			"duration_ms": ms,
		}
		if result.action:
			entry["action"] = result.action
			_announce(turn, call.id, result.action)
		turn.tool_log.append(entry)
		reply = prompt.tool_message(call, result, turn.nonce)
		cleaned, kinds = redact_messages([reply], turn.redaction)
		turn.redacted.update(kinds)
		messages.extend(cleaned)
		if result.error_code == "tool_limit":
			turn.limit_hit = True


def _announce(turn: Turn, call_id: str, name: str) -> None:
	# job code: the proposal must survive a later failure of the turn, and be readable when the card loads
	frappe.db.commit()
	turn.pub.action(call_id, action_store.present(action_store.get_own(name)))
