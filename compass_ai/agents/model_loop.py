"""The model loop of one agent run. Same steps and limits as the chat loop, without streaming to a
user. It reuses the chat helpers and the tool registry; a write tool only ever creates a proposal."""

from __future__ import annotations

import dataclasses
import time
from collections.abc import Sequence
from dataclasses import dataclass, field

import frappe
from frappe import _

from compass_ai import extensions, field_access, providers, usage
from compass_ai.agents import common, eligibility
from compass_ai.chat import prompt
from compass_ai.chat.accumulator import Accumulator
from compass_ai.chat.loop_helpers import fallback_counts, limit_message, refuse_all
from compass_ai.chat.stream import summarize_arguments
from compass_ai.constants import LOOP_MAX_SECONDS, MAX_OUTPUT_TOKENS, MAX_STEPS, MAX_TOOL_CALLS_PER_STEP
from compass_ai.exceptions import AIOff, CompassError
from compass_ai.guardrails import redact_messages
from compass_ai.guardrails.stream import redact_events
from compass_ai.llm.client import connect
from compass_ai.llm.prompts import new_nonce
from compass_ai.redaction_options import current_options
from compass_ai.skills import loader
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context
from compass_ai.types import ChatMessage, ChatOptions, RedactionOptions, ToolCall, ToolContext

TEMPERATURE = 0.2
UNATTENDED_NOTE = (
	"This is a scheduled agent run. Nobody is watching and nobody can answer questions. Follow the "
	"instructions in the question. A tool that changes data only creates a proposal that a person "
	"approves or rejects later: never say that a change was made. End with a short report."
)


@dataclass
class RunState:
	"""Collected while the loop runs, so that a failed run still shows what it used."""

	run: str
	agent: str
	owner: str
	steps: int = 0
	tokens_in: int = 0
	tokens_out: int = 0
	text: str = ""
	tool_log: list[dict] = field(default_factory=list)
	sources: list[dict] = field(default_factory=list)

	def counters(self) -> dict[str, int]:
		return {"steps": self.steps, "tokens_in": self.tokens_in, "tokens_out": self.tokens_out}


@dataclass
class _Session:
	ctx: ToolContext
	nonce: str
	names: frozenset[str]
	redaction: RedactionOptions


class AgentStopped(CompassError):
	"""The owner lost the right to run agents; `code` is the reason."""


def run(state: RunState, instructions: str, tools: Sequence[str]) -> None:
	"""Fill `state`. The session user must already be the owner."""
	ai = providers.ai_state()
	if ai.kind != "active":
		raise AIOff(ai.kind)
	usage.check_budget(state.owner)
	wanted = set(tools)
	specs = tuple(s for s in registry.offered(ai.rag == "on") if s.name in wanted)
	ctx = new_tool_context(state.owner, "", "", field_access.blocks(state.owner))
	session = _Session(
		ctx=dataclasses.replace(ctx, agent_run=state.run),
		nonce=new_nonce(),
		names=frozenset(s.name for s in specs),
		redaction=current_options(),
	)
	messages = _prompt(state.owner, instructions, session)
	config = providers.client("chat")
	client = connect(config)
	try:
		opts = ChatOptions(
			max_tokens=MAX_OUTPUT_TOKENS, temperature=TEMPERATURE, tools=registry.tool_schemas(specs)
		)
		_steps(state, session, client, messages, opts)
	except CompassError as exc:
		if exc.code not in ("budget", "stopped") and not isinstance(exc, AgentStopped):
			usage.count_error(config.name)
		raise
	finally:
		client.close()
		state.sources = [
			{"n": s.n, "doctype": s.doctype, "docname": s.docname, "label": s.label}
			for s in session.ctx.sources.as_list()
		]


def _prompt(owner: str, instructions: str, session: _Session) -> list[ChatMessage]:
	assembled = prompt.assemble(
		instructions,
		blocks=(),
		history=(),
		contributions=extensions.prompt_contributions(owner),
		skill_lines=loader.catalog_lines() if "load_skill" in session.names else (),
		nonce=session.nonce,
		today=frappe.utils.today(),
		tz=frappe.utils.get_system_timezone(),
		lang=frappe.local.lang,
		tools_offered=bool(session.names),
		offered_tools=session.names,
	)
	messages = [assembled.messages[0], ChatMessage("system", UNATTENDED_NOTE), *assembled.messages[1:]]
	return redact_messages(messages, session.redaction)[0]


def _steps(state: RunState, session: _Session, client, messages: list, opts: ChatOptions) -> None:
	started = time.monotonic()
	for _step in range(MAX_STEPS):
		reason = eligibility.stop_reason(state.owner)
		if reason:
			raise AgentStopped(reason)
		if time.monotonic() - started > LOOP_MAX_SECONDS:
			break
		usage.check_budget(state.owner)
		acc = _ask(session, client, messages, opts)
		state.steps += 1
		tin, tout = fallback_counts(messages, acc)
		usage.record(state.owner, client.provider, tin, tout)
		state.tokens_in += tin
		state.tokens_out += tout
		state.text = acc.text or state.text
		# the sweep reads `modified` to tell a live run from a dead one
		frappe.db.set_value(common.RUN, state.run, state.counters())
		# job code: keep the usage and the progress if a later step fails
		frappe.db.commit()
		if acc.finish_reason == "length" and acc.calls:
			# cut-off arguments are never executed
			messages.append(acc.as_assistant_message())
			messages.extend(refuse_all(acc, "invalid_arguments"))
			continue
		if not acc.calls:
			if not acc.text.strip():
				raise CompassError("empty_answer")
			return
		messages.append(acc.as_assistant_message())
		for i, call in enumerate(acc.calls):
			if i >= MAX_TOOL_CALLS_PER_STEP:
				messages.append(limit_message(call))  # answered, not run
				continue
			messages.extend(_run_call(state, session, call))
	state.text = state.text or _("I could not finish the answer within the step limit.")


def _ask(session: _Session, client, messages: list, opts: ChatOptions) -> Accumulator:
	acc = Accumulator()
	for event in redact_events(client.chat_stream(messages, opts), session.redaction, set()):
		acc.add(event)
	return acc


def _run_call(state: RunState, session: _Session, call: ToolCall) -> list[ChatMessage]:
	started = time.monotonic()
	# the registry does not know the tool list of this agent, so a call outside it is refused here
	if call.name not in session.names:
		reply = ChatMessage("tool", registry.ERROR_TEXTS["unknown_tool"], tool_call_id=call.id)
		ok = False
	else:
		# the registry runs handlers in db.read_only(), which needs a clean transaction
		frappe.db.commit()
		result = registry.call(call.name, call.arguments, session.ctx)
		# a proposal made by this call must survive a later failure of the run
		frappe.db.commit()
		if result.error_code == "tool_failed":
			usage.count_tool_error(call.name)
		reply = prompt.tool_message(call, result, session.nonce)
		ok = result.ok
	state.tool_log.append(
		{
			"name": call.name,
			"summary": summarize_arguments(call.arguments),
			"status": "ok" if ok else "error",
			"duration_ms": int((time.monotonic() - started) * 1000),
		}
	)
	return redact_messages([reply], session.redaction)[0]
