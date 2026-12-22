"""Next steps for one document: a short, bounded agent run without a stored conversation.
Runs as the requester with the read-only tools of the registry, so every lookup passes the same
permission and app gates as the chat. Nothing here can write."""

from __future__ import annotations

import secrets
import time
import uuid

import frappe
from frappe.realtime import get_user_room

from compass_ai import field_access, providers, usage
from compass_ai.chat.accumulator import Accumulator
from compass_ai.chat.loop_helpers import fallback_counts, limit_message
from compass_ai.chat.prompt import tool_message
from compass_ai.constants import (
	MAX_TOOL_CALLS_PER_STEP,
	NEXT_STEPS_JOB_TIMEOUT_S,
	NEXT_STEPS_MAX_TOKENS,
	NEXT_STEPS_MAX_TOOL_ROUNDS,
	RESULT_MAX_CHARS,
)
from compass_ai.exceptions import AIOff, CompassError, ProviderBadResponse, ProviderError
from compass_ai.guardrails import redact, redact_messages
from compass_ai.guardrails.stream import redact_events
from compass_ai.llm.client import connect
from compass_ai.llm.next_steps_prompt import FINAL_ROUND_NOTE, next_steps_messages
from compass_ai.redaction_options import current_options
from compass_ai.summary import service
from compass_ai.summary.stream import SummaryStream
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context
from compass_ai.types import ChatMessage, ChatOptions, ToolSpec

DELTA_EVENT = "compass_ai:next_steps_delta"
STEP_EVENT = "compass_ai:next_steps_step"
DONE_EVENT = "compass_ai:next_steps_done"
# a skill text is no help here and would only cost tokens
EXCLUDED_TOOLS = frozenset({"load_skill"})
TEMPERATURE = 0.2
EMPTY_ATTEMPTS = 2  # one retry when a reasoning model spends everything on thinking


def enqueue_next_steps(doctype: str, name: str, user: str) -> dict[str, str]:
	request_id = str(uuid.uuid4())
	frappe.enqueue(
		"compass_ai.summary.next_steps.run",
		queue="long",
		timeout=NEXT_STEPS_JOB_TIMEOUT_S,
		job_id=f"compass_ns:{doctype}:{name}:{user}",
		deduplicate=True,
		doctype=doctype,
		name=name,
		user=user,
		request_id=request_id,
	)
	return {"status": "queued", "request_id": request_id}


def read_tools(rag_on: bool) -> tuple[ToolSpec, ...]:
	return tuple(s for s in registry.offered(rag_on) if s.read_only and s.name not in EXCLUDED_TOOLS)


class NextStepsRun:
	def __init__(self, client, config_name: str, messages: list[ChatMessage], specs, ids: tuple) -> None:
		self.client, self.provider, self.messages = client, config_name, messages
		self.specs = specs
		self.user, self.request_id, self.doctype, self.name = ids
		self.nonce = secrets.token_hex(4)
		self.redaction = current_options()
		self.redacted: set[str] = set()
		self.ctx = new_tool_context(self.user, "", "", field_access.blocks(self.user))
		self.stream = SummaryStream(
			self.user,
			self.request_id,
			self.doctype,
			self.name,
			lambda: service.may_read(self.doctype, self.name, self.user),
			event=DELTA_EVENT,
		)

	def go(self) -> str:
		tools = registry.tool_schemas(self.specs)
		for _round in range(NEXT_STEPS_MAX_TOOL_ROUNDS):
			acc = self._turn(tools)
			if not acc.calls:
				return acc.text.strip()
			self.messages.append(acc.as_assistant_message())
			self._run_calls(acc)
		self.messages.append(ChatMessage("user", FINAL_ROUND_NOTE))
		return self._turn(()).text.strip()

	def _turn(self, tools: tuple[dict, ...]) -> Accumulator:
		options = ChatOptions(
			max_tokens=NEXT_STEPS_MAX_TOKENS, temperature=TEMPERATURE, tools=tools, timeout_s=60
		)
		acc = Accumulator()
		for attempt in range(EMPTY_ATTEMPTS):
			usage.check_budget(self.user)
			if not service.may_read(self.doctype, self.name, self.user):
				raise frappe.PermissionError  # access may have gone between two turns
			acc = self._once(options)
			if (acc.calls and tools) or acc.text.strip():
				break
			if attempt + 1 < EMPTY_ATTEMPTS:
				self.stream.reset()
		return acc

	def _once(self, options: ChatOptions) -> Accumulator:
		acc = Accumulator()
		events = self.client.chat_stream(self.messages, options)
		for ev in redact_events(events, self.redaction, self.redacted):
			acc.add(ev)
			if ev.kind == "text":  # reasoning never reaches the UI
				self.stream.add(ev.text)
		tin, tout = fallback_counts(self.messages, acc)
		usage.record(self.user, self.provider, tin, tout)
		if acc.calls and options.tools:
			# text before a tool call is a half sentence of a plan, not the answer
			if acc.text.strip():
				self.stream.reset()
		else:
			self.stream.flush()
		return acc

	def _run_calls(self, acc: Accumulator) -> None:
		for i, call in enumerate(acc.calls):
			if i >= MAX_TOOL_CALLS_PER_STEP:
				self.messages.append(limit_message(call))  # answered, not run
				continue
			# job code: the registry runs handlers in db.read_only(), which needs a clean transaction
			frappe.db.commit()
			self._publish_step(call.name, "running")
			result = registry.call(call.name, call.arguments, self.ctx)
			if result.error_code == "tool_failed":
				usage.count_tool_error(call.name)
			self._publish_step(call.name, "ok" if result.ok else "error")
			cleaned, kinds = redact_messages([tool_message(call, result, self.nonce)], self.redaction)
			self.redacted.update(kinds)
			self.messages.extend(cleaned)

	def _publish_step(self, tool: str, status: str) -> None:
		payload = {
			"request_id": self.request_id,
			"doctype": self.doctype,
			"name": self.name,
			"tool": tool,
			"status": status,
		}
		try:
			# the room is explicit: with `user` alone a task id of the caller would win over the user
			frappe.publish_realtime(
				event=STEP_EVENT, message=payload, room=get_user_room(self.user), user=self.user
			)
		except Exception:
			# never into the job: log the request id only
			frappe.logger("compass_ai").error("next steps step failed request_id=%s", self.request_id)


def _next_steps(doctype: str, name: str, user: str, request_id: str) -> str:
	state = providers.ai_state()
	if state.kind != "active":
		raise AIOff(state.kind)
	usage.check_budget(user)
	if not service.may_read(doctype, name, user):
		raise frappe.PermissionError
	data = service.build_input(service.flatten(field_access.snapshot(doctype, name, user)))
	if data.state != "ok":
		raise CompassError(data.state)
	language = frappe.translate.get_user_lang(user)
	cleaned = redact(data.text, current_options())
	messages = next_steps_messages(
		cleaned.text, doctype, name, secrets.token_hex(4), language, NEXT_STEPS_MAX_TOOL_ROUNDS
	)
	config = providers.client("chat")
	client = connect(config)
	started = time.monotonic()
	run = NextStepsRun(
		client, config.name, messages, read_tools(state.rag == "on"), (user, request_id, doctype, name)
	)
	run.redacted.update(cleaned.kinds)
	try:
		text = run.go()
	except ProviderError:
		usage.count_error(config.name)
		raise
	finally:
		client.close()
		frappe.logger("compass_ai").info(
			"next steps request_id=%s duration_ms=%d", request_id, int((time.monotonic() - started) * 1000)
		)
	if not text:
		raise ProviderBadResponse("empty")
	return service.with_redaction_note(text[:RESULT_MAX_CHARS], run.redacted)


def run(doctype: str, name: str, user: str, request_id: str) -> None:
	if frappe.session.user != user:  # enqueue carried the user over, the job never switches user
		raise frappe.PermissionError
	frappe.set_user_lang(user)
	try:
		text = _next_steps(doctype, name, user, request_id)
	except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
		raise  # Frappe retries the job
	except Exception as exc:
		kind = service.error_kind(exc)
		service.publish_result(user, request_id, doctype, name, error_kind=kind, event=DONE_EVENT)
	else:
		service.publish_result(user, request_id, doctype, name, text=text, event=DONE_EVENT)
